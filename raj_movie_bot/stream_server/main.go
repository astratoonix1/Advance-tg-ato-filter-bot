package main

import (
	"context"
	"crypto/hmac"
	"crypto/sha256"
	"encoding/base64"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"html/template"
	"io"
	"net/http"
	"os"
	"os/signal"
	"path/filepath"
	"strconv"
	"strings"
	"sync"
	"sync/atomic"
	"syscall"
	"time"

	"github.com/google/uuid"
	"github.com/gotd/contrib/middleware/floodwait"
	"github.com/gotd/contrib/middleware/ratelimit"
	"github.com/gotd/td/telegram"
	"github.com/gotd/td/telegram/dcs"
	"github.com/gotd/td/tg"
	"go.uber.org/zap"
	"go.uber.org/zap/zapcore"
	"golang.org/x/time/rate"
)

// ============================================================
// CONFIG
// ============================================================

type Config struct {
	MainBotToken string   // BOT_TOKEN — primary MTProto bot
	BotTokens    []string // BOT_TOKEN + optional MULTI_TOKEN1..20
	APIID        int
	APIHash      string
	StreamSecret string // STREAM_SECRET — shared HMAC-SHA256 key with Python bot
	FQDN         string // Optional public base URL (falls back to request Host)
	BindHost     string // STREAM_BIND_HOST (empty = all interfaces; 127.0.0.1 for local sidecar)
	Port         string

	// Streaming tuning (same defaults as original Go engine)
	StreamConcurrency int // STREAM_CONCURRENCY (default: 4)
	StreamBufferCount int // STREAM_BUFFER_COUNT (default: 8)
	StreamTimeoutSec  int // STREAM_TIMEOUT_SEC  (default: 30)
	StreamMaxRetries  int // STREAM_MAX_RETRIES  (default: 3)
}

func loadConfig() (*Config, error) {
	cfg := &Config{}
	var errs []string

	mainToken := strings.TrimSpace(os.Getenv("BOT_TOKEN"))
	if mainToken == "" {
		errs = append(errs, "BOT_TOKEN missing")
	} else {
		cfg.MainBotToken = mainToken
		cfg.BotTokens = append(cfg.BotTokens, mainToken)
	}
	for i := 1; i <= 20; i++ {
		if t := strings.TrimSpace(os.Getenv(fmt.Sprintf("MULTI_TOKEN%d", i))); t != "" {
			cfg.BotTokens = append(cfg.BotTokens, t)
		}
	}

	apiIDStr := strings.TrimSpace(os.Getenv("API_ID"))
	if apiIDStr == "" {
		errs = append(errs, "API_ID missing")
	} else if id, err := strconv.Atoi(apiIDStr); err != nil || id <= 0 {
		errs = append(errs, "API_ID invalid")
	} else {
		cfg.APIID = id
	}

	cfg.APIHash = strings.TrimSpace(os.Getenv("API_HASH"))
	if cfg.APIHash == "" {
		errs = append(errs, "API_HASH missing")
	}

	cfg.StreamSecret = strings.TrimSpace(os.Getenv("STREAM_SECRET"))
	if len(cfg.StreamSecret) < 16 {
		errs = append(errs, "STREAM_SECRET missing or shorter than 16 characters")
	}

	cfg.FQDN = strings.TrimSpace(os.Getenv("FQDN"))
	cfg.BindHost = strings.TrimSpace(os.Getenv("STREAM_BIND_HOST"))
	cfg.Port = firstEnv("PORT", "8080")

	cfg.StreamConcurrency = envInt("STREAM_CONCURRENCY", 4)
	cfg.StreamBufferCount = envInt("STREAM_BUFFER_COUNT", 8)
	cfg.StreamTimeoutSec = envInt("STREAM_TIMEOUT_SEC", 30)
	cfg.StreamMaxRetries = envInt("STREAM_MAX_RETRIES", 3)

	if len(errs) > 0 {
		return nil, fmt.Errorf("config errors: %s", strings.Join(errs, " | "))
	}
	return cfg, nil
}

func (c *Config) baseURLForRequest(r *http.Request) string {
	if c.FQDN != "" {
		fqdn := strings.TrimRight(c.FQDN, "/")
		if !strings.HasPrefix(fqdn, "http://") && !strings.HasPrefix(fqdn, "https://") {
			fqdn = "https://" + fqdn
		}
		return fqdn
	}
	scheme := "https"
	if proto := strings.TrimSpace(r.Header.Get("X-Forwarded-Proto")); proto == "http" || proto == "https" {
		scheme = proto
	} else if r.TLS == nil {
		scheme = "http"
	}
	return fmt.Sprintf("%s://%s", scheme, r.Host)
}

func firstEnv(keys ...string) string {
	for _, k := range keys {
		if v := strings.TrimSpace(os.Getenv(k)); v != "" {
			return v
		}
	}
	return ""
}

func envInt(key string, defaultVal int) int {
	if v := strings.TrimSpace(os.Getenv(key)); v != "" {
		if n, err := strconv.Atoi(v); err == nil && n > 0 {
			return n
		}
	}
	return defaultVal
}

// ============================================================
// STATELESS HMAC-SHA256 STREAM TOKEN
// Format: <base64url(json_payload)>.<hmac_sha256_hex>
// No password prompt and no manual Access ID gate — entitlement
// is verified by the Telegram bot before issuing the signed link.
// ============================================================

type StreamClaims struct {
	ChannelID int64  `json:"cid"`
	MessageID int    `json:"mid"`
	FileName  string `json:"fn"`
	FileSize  int64  `json:"fs"`
	MimeType  string `json:"mt"`
	UserID    int64  `json:"uid"`
	ExpiresAt int64  `json:"exp"`
}

var (
	errInvalidToken = errors.New("invalid stream token")
	errExpiredToken = errors.New("stream link expired")
)

func verifyStreamToken(token, secret string) (*StreamClaims, string, error) {
	if token == "" || secret == "" {
		return nil, "", errInvalidToken
	}
	parts := strings.SplitN(token, ".", 2)
	if len(parts) != 2 || parts[0] == "" || parts[1] == "" {
		return nil, "", errInvalidToken
	}
	payloadB64, sigHex := parts[0], strings.ToLower(parts[1])

	mac := hmac.New(sha256.New, []byte(secret))
	mac.Write([]byte(payloadB64))
	expectedHex := hex.EncodeToString(mac.Sum(nil))
	if !hmac.Equal([]byte(sigHex), []byte(expectedHex)) {
		return nil, "", errInvalidToken
	}

	raw, err := base64.RawURLEncoding.DecodeString(payloadB64)
	if err != nil {
		return nil, "", errInvalidToken
	}

	var claims StreamClaims
	if err := json.Unmarshal(raw, &claims); err != nil {
		return nil, "", errInvalidToken
	}
	if claims.ChannelID <= 0 || claims.MessageID <= 0 {
		return nil, "", errInvalidToken
	}
	if claims.ExpiresAt <= 0 || time.Now().Unix() >= claims.ExpiresAt {
		return nil, "", errExpiredToken
	}
	claims.ChannelID = toInternalChannelID(claims.ChannelID)
	if claims.FileName == "" {
		claims.FileName = "video.mp4"
	}
	if claims.MimeType == "" {
		claims.MimeType = "video/mp4"
	}

	sum := sha256.Sum256([]byte(token))
	tokenKey := hex.EncodeToString(sum[:12])
	return &claims, tokenKey, nil
}

// ============================================================
// IN-MEMORY LIVE VIEWER TRACKER (30s sliding window, no Redis)
// ============================================================

const liveWindowSecs = 30

type LiveTracker struct {
	mu      sync.RWMutex
	viewers map[string]map[string]int64
}

func newLiveTracker() *LiveTracker {
	return &LiveTracker{viewers: make(map[string]map[string]int64)}
}

func (l *LiveTracker) Heartbeat(key, deviceID string) {
	now := time.Now().Unix()
	cutoff := now - liveWindowSecs

	l.mu.Lock()
	defer l.mu.Unlock()
	m, ok := l.viewers[key]
	if !ok {
		m = make(map[string]int64)
		l.viewers[key] = m
	}
	m[deviceID] = now
	for dev, ts := range m {
		if ts < cutoff {
			delete(m, dev)
		}
	}
}

func (l *LiveTracker) Count(key string) int {
	now := time.Now().Unix()
	cutoff := now - liveWindowSecs

	l.mu.Lock()
	defer l.mu.Unlock()
	m, ok := l.viewers[key]
	if !ok {
		return 0
	}
	for dev, ts := range m {
		if ts < cutoff {
			delete(m, dev)
		}
	}
	if len(m) == 0 {
		delete(l.viewers, key)
		return 0
	}
	return len(m)
}

func (l *LiveTracker) Cleanup() {
	cutoff := time.Now().Unix() - liveWindowSecs
	l.mu.Lock()
	defer l.mu.Unlock()
	for key, m := range l.viewers {
		for dev, ts := range m {
			if ts < cutoff {
				delete(m, dev)
			}
		}
		if len(m) == 0 {
			delete(l.viewers, key)
		}
	}
}

// ============================================================
// MTPROTO CLIENT POOL
// Uses message_id + channel_id directly over MTProto —
// supports large files (up to 4GB+) with HTTP Range seeking.
// ============================================================

func calculateBlockSize(start, end int64) int64 {
	size := end - start + 1
	switch {
	case size < 512*1024:
		return 64 * 1024 // < 512KB  -> 64KB blocks
	case size < 4*1024*1024:
		return 256 * 1024 // < 4MB    -> 256KB blocks
	case size < 32*1024*1024:
		return 512 * 1024 // < 32MB   -> 512KB blocks
	default:
		return 1024 * 1024 // default  -> 1MB blocks
	}
}

type MTProtoPool struct {
	bots   []*mtBot
	index  atomic.Uint64
	mu     sync.RWMutex
	logger *zap.Logger
}

type mtBot struct {
	client *telegram.Client
	api    *tg.Client
	token  string
	ready  bool
	mu     sync.Mutex
}

func (b *mtBot) isReady() bool {
	b.mu.Lock()
	defer b.mu.Unlock()
	return b.ready
}

func newMTProtoPool(ctx context.Context, apiID int, apiHash string, tokens []string, logger *zap.Logger) *MTProtoPool {
	pool := &MTProtoPool{logger: logger}
	for _, token := range tokens {
		pool.bots = append(pool.bots, &mtBot{token: token})
	}
	for _, bot := range pool.bots {
		go func(b *mtBot) {
			pool.startBot(ctx, apiID, apiHash, b)
		}(bot)
	}
	return pool
}

func getFloodMiddleware() []telegram.Middleware {
	waiter := floodwait.NewSimpleWaiter().WithMaxRetries(10)
	limiter := ratelimit.New(rate.Every(100*time.Millisecond), 5)
	return []telegram.Middleware{waiter, limiter}
}

func (p *MTProtoPool) startBot(ctx context.Context, apiID int, apiHash string, b *mtBot) {
	for {
		select {
		case <-ctx.Done():
			return
		default:
		}

		client := telegram.NewClient(apiID, apiHash, telegram.Options{
			DCList:      dcs.Prod(),
			Logger:      p.logger.Named("mtproto"),
			Middlewares: getFloodMiddleware(),
		})

		err := client.Run(ctx, func(ctx context.Context) error {
			if _, err := client.Auth().Bot(ctx, b.token); err != nil {
				return fmt.Errorf("bot auth failed: %w", err)
			}

			b.mu.Lock()
			b.client = client
			b.api = tg.NewClient(client)
			b.ready = true
			b.mu.Unlock()

			p.logger.Info("MTProto bot authenticated")

			<-ctx.Done()
			return nil
		})

		b.mu.Lock()
		b.ready = false
		b.mu.Unlock()

		if err != nil && ctx.Err() == nil {
			p.logger.Warn("MTProto reconnecting...", zap.Error(err))
			select {
			case <-ctx.Done():
				return
			case <-time.After(5 * time.Second):
			}
		} else {
			return
		}
	}
}

func (p *MTProtoPool) nextReady() *mtBot {
	p.mu.RLock()
	defer p.mu.RUnlock()
	total := len(p.bots)
	if total == 0 {
		return nil
	}
	start := int(p.index.Add(1)-1) % total
	for i := 0; i < total; i++ {
		b := p.bots[(start+i)%total]
		if b.isReady() {
			return b
		}
	}
	return nil
}

func (p *MTProtoPool) isAnyReady() bool {
	return p.nextReady() != nil
}

func (p *MTProtoPool) getFileLocation(ctx context.Context, channelID int64, messageID int) (*tg.InputDocumentFileLocation, int64, *tg.Client, error) {
	bot := p.nextReady()
	if bot == nil {
		return nil, 0, nil, fmt.Errorf("MTProto bot not ready")
	}

	bot.mu.Lock()
	api := bot.api
	bot.mu.Unlock()

	inputChan := &tg.InputChannel{ChannelID: channelID}

	result, err := api.ChannelsGetChannels(ctx, []tg.InputChannelClass{inputChan})
	if err != nil {
		return nil, 0, nil, fmt.Errorf("get channel: %w", err)
	}

	var accessHash int64
	if chats, ok := result.(*tg.MessagesChats); ok {
		for _, chat := range chats.Chats {
			if ch, ok := chat.(*tg.Channel); ok && ch.ID == channelID {
				accessHash = ch.AccessHash
				break
			}
		}
	}
	inputChan.AccessHash = accessHash

	msgs, err := api.ChannelsGetMessages(ctx, &tg.ChannelsGetMessagesRequest{
		Channel: inputChan,
		ID:      []tg.InputMessageClass{&tg.InputMessageID{ID: messageID}},
	})
	if err != nil {
		return nil, 0, nil, fmt.Errorf("get message: %w", err)
	}

	var messages []tg.MessageClass
	switch m := msgs.(type) {
	case *tg.MessagesMessages:
		messages = m.Messages
	case *tg.MessagesMessagesSlice:
		messages = m.Messages
	case *tg.MessagesChannelMessages:
		messages = m.Messages
	}

	for _, msg := range messages {
		m, ok := msg.(*tg.Message)
		if !ok {
			continue
		}
		media, ok := m.Media.(*tg.MessageMediaDocument)
		if !ok {
			continue
		}
		doc, ok := media.Document.(*tg.Document)
		if !ok {
			continue
		}
		return &tg.InputDocumentFileLocation{
			ID:            doc.ID,
			AccessHash:    doc.AccessHash,
			FileReference: doc.FileReference,
		}, doc.Size, api, nil
	}

	return nil, 0, nil, fmt.Errorf("no document in message %d", messageID)
}

// ============================================================
// TgFileReader — Concurrent Prefetching MTProto Reader
// ============================================================

type TgFileReader struct {
	ctx    context.Context
	cancel context.CancelFunc
	api    *tg.Client
	cfg    *Config

	location   *tg.InputDocumentFileLocation
	start      int64
	end        int64
	blockSize  int64
	totalBytes int64

	blockQueue   chan []byte
	currentBlock []byte
	blockOffset  int64
	bytesRead    int64

	closeOnce sync.Once
}

func newTgFileReader(ctx context.Context, api *tg.Client, cfg *Config,
	location *tg.InputDocumentFileLocation, start, end int64) *TgFileReader {

	ctx, cancel := context.WithCancel(ctx)
	blockSize := calculateBlockSize(start, end)

	r := &TgFileReader{
		ctx:        ctx,
		cancel:     cancel,
		api:        api,
		cfg:        cfg,
		location:   location,
		start:      start,
		end:        end,
		blockSize:  blockSize,
		totalBytes: end - start + 1,
		blockQueue: make(chan []byte, cfg.StreamBufferCount),
	}
	go r.prefetch()
	return r
}

func (r *TgFileReader) Close() {
	r.closeOnce.Do(func() { r.cancel() })
}

func (r *TgFileReader) Read(p []byte) (n int, err error) {
	if r.bytesRead >= r.totalBytes {
		return 0, io.EOF
	}

	if r.blockOffset >= int64(len(r.currentBlock)) {
		select {
		case block, ok := <-r.blockQueue:
			if !ok {
				if r.bytesRead >= r.totalBytes {
					return 0, io.EOF
				}
				return 0, fmt.Errorf("pipe drained")
			}
			r.currentBlock = block
			r.blockOffset = 0
		case <-r.ctx.Done():
			return 0, r.ctx.Err()
		}
	}

	n = copy(p, r.currentBlock[r.blockOffset:])
	r.blockOffset += int64(n)
	r.bytesRead += int64(n)
	return n, nil
}

func (r *TgFileReader) prefetch() {
	defer close(r.blockQueue)

	alignedStart := r.start - (r.start % r.blockSize)
	leftTrim := r.start - alignedStart
	rightTrim := (r.end % r.blockSize) + 1
	totalBlocks := int((r.end - alignedStart + r.blockSize) / r.blockSize)

	currentBlock := 0
	offset := alignedStart

	for currentBlock < totalBlocks {
		select {
		case <-r.ctx.Done():
			return
		default:
		}

		batchSize := r.cfg.StreamConcurrency
		if batchSize > totalBlocks-currentBlock {
			batchSize = totalBlocks - currentBlock
		}
		blocks := make([][]byte, batchSize)

		var wg sync.WaitGroup
		var fetchErr error
		var errMu sync.Mutex

		for i := 0; i < batchSize; i++ {
			wg.Add(1)
			go func(idx int) {
				defer wg.Done()
				blockNum := currentBlock + idx
				blockOffset := offset + int64(idx)*r.blockSize

				data, err := r.downloadWithRetry(blockOffset)
				if err != nil {
					errMu.Lock()
					if fetchErr == nil {
						fetchErr = err
					}
					errMu.Unlock()
					return
				}

				dataLen := int64(len(data))
				lt := leftTrim
				rt := rightTrim
				if totalBlocks == 1 {
					if rt > dataLen {
						rt = dataLen
					}
					if lt > dataLen {
						lt = dataLen
					}
					if lt > rt {
						lt = rt
					}
					data = data[lt:rt]
				} else if blockNum == 0 {
					if lt > dataLen {
						lt = dataLen
					}
					data = data[lt:]
				} else if blockNum == totalBlocks-1 {
					if dataLen > rt {
						data = data[:rt]
					}
				}
				blocks[idx] = data
			}(i)
		}
		wg.Wait()

		if fetchErr != nil && r.ctx.Err() == nil {
			return
		}

		for _, block := range blocks {
			if block == nil {
				return
			}
			select {
			case r.blockQueue <- block:
			case <-r.ctx.Done():
				return
			}
		}

		currentBlock += batchSize
		offset += r.blockSize * int64(batchSize)
	}
}

func (r *TgFileReader) downloadWithRetry(offset int64) ([]byte, error) {
	backoff := 100 * time.Millisecond
	const maxBackoff = 15 * time.Second
	var lastErr error

	for attempt := 0; attempt < r.cfg.StreamMaxRetries; attempt++ {
		if r.ctx.Err() != nil {
			return nil, r.ctx.Err()
		}

		timeout := time.Duration(r.cfg.StreamTimeoutSec) * time.Second
		ctx, cancel := context.WithTimeout(r.ctx, timeout)
		data, err := r.downloadBlock(ctx, offset)
		cancel()

		if err == nil {
			return data, nil
		}
		lastErr = err

		if r.ctx.Err() != nil {
			return nil, r.ctx.Err()
		}

		select {
		case <-time.After(backoff):
			backoff *= 2
			if backoff > maxBackoff {
				backoff = maxBackoff
			}
		case <-r.ctx.Done():
			return nil, r.ctx.Err()
		}
	}
	return nil, fmt.Errorf("max retries exceeded: %w", lastErr)
}

func (r *TgFileReader) downloadBlock(ctx context.Context, offset int64) ([]byte, error) {
	res, err := r.api.UploadGetFile(ctx, &tg.UploadGetFileRequest{
		Location: r.location,
		Offset:   offset,
		Limit:    int(r.blockSize),
	})
	if err != nil {
		return nil, err
	}
	switch result := res.(type) {
	case *tg.UploadFile:
		return result.Bytes, nil
	default:
		return nil, fmt.Errorf("unexpected response: %T", res)
	}
}

// ============================================================
// APP & HTTP HANDLERS
// ============================================================

type App struct {
	cfg    *Config
	mtPool *MTProtoPool
	live   *LiveTracker
	tmpl   *template.Template
	logger *zap.Logger
}

type WatchData struct {
	FileName    string
	FileSize    string
	MimeType    string
	StreamURL   string
	DownloadURL string
	WatchURL    string
	ViewCount   string
	LiveCount   string
	Slug        string
}

func (a *App) serveHTTP(w http.ResponseWriter, r *http.Request) {
	if r.Method == http.MethodOptions {
		w.Header().Set("Access-Control-Allow-Methods", "GET, HEAD, OPTIONS")
		w.Header().Set("Access-Control-Allow-Headers", "Range, Content-Type")
		w.WriteHeader(http.StatusNoContent)
		return
	}

	path := r.URL.Path
	switch {
	case path == "/" || path == "/health" || path == "/ping":
		status := "starting"
		if a.mtPool.isAnyReady() {
			status = "ok"
		}
		w.Header().Set("Content-Type", "application/json")
		fmt.Fprintf(w, `{"status":"%s","service":"stream_server"}`, status)
	case strings.HasPrefix(path, "/watch/"):
		token := strings.TrimPrefix(path, "/watch/")
		a.handleWatch(w, r, token)
	case strings.HasPrefix(path, "/stream/"):
		token := strings.TrimPrefix(path, "/stream/")
		a.handleStream(w, r, token, false)
	case strings.HasPrefix(path, "/dl/"):
		token := strings.TrimPrefix(path, "/dl/")
		a.handleStream(w, r, token, true)
	case strings.HasPrefix(path, "/heartbeat/"):
		token := strings.TrimPrefix(path, "/heartbeat/")
		a.handleHeartbeat(w, r, token)
	case strings.HasPrefix(path, "/livecount/"):
		token := strings.TrimPrefix(path, "/livecount/")
		a.handleLiveCount(w, r, token)
	default:
		http.NotFound(w, r)
	}
}

func (a *App) writeTokenError(w http.ResponseWriter, err error) {
	if errors.Is(err, errExpiredToken) {
		http.Error(w, "This stream link has expired. Please request a fresh link from the bot.", http.StatusGone)
		return
	}
	http.Error(w, "Invalid or unauthorized stream link.", http.StatusForbidden)
}

func (a *App) handleHeartbeat(w http.ResponseWriter, r *http.Request, token string) {
	_, key, err := verifyStreamToken(token, a.cfg.StreamSecret)
	if err != nil {
		a.writeTokenError(w, err)
		return
	}
	deviceID := getOrSetDeviceID(w, r)
	a.live.Heartbeat(key, deviceID)
	w.Header().Set("Content-Type", "application/json")
	fmt.Fprint(w, `{"ok":true}`)
}

func (a *App) handleLiveCount(w http.ResponseWriter, r *http.Request, token string) {
	_, key, err := verifyStreamToken(token, a.cfg.StreamSecret)
	if err != nil {
		a.writeTokenError(w, err)
		return
	}
	n := a.live.Count(key)
	w.Header().Set("Content-Type", "application/json")
	fmt.Fprintf(w, `{"live":%d}`, n)
}

func (a *App) handleWatch(w http.ResponseWriter, r *http.Request, token string) {
	claims, key, err := verifyStreamToken(token, a.cfg.StreamSecret)
	if err != nil {
		a.writeTokenError(w, err)
		return
	}

	deviceID := getOrSetDeviceID(w, r)
	a.live.Heartbeat(key, deviceID)
	live := a.live.Count(key)

	base := a.cfg.baseURLForRequest(r)
	data := WatchData{
		FileName:    claims.FileName,
		FileSize:    formatSize(claims.FileSize),
		MimeType:    claims.MimeType,
		StreamURL:   fmt.Sprintf("%s/stream/%s", base, token),
		DownloadURL: fmt.Sprintf("%s/dl/%s", base, token),
		WatchURL:    fmt.Sprintf("%s/watch/%s", base, token),
		ViewCount:   fmt.Sprintf("%d", live),
		LiveCount:   fmt.Sprintf("%d", live),
		Slug:        token,
	}

	w.Header().Set("Content-Type", "text/html; charset=utf-8")
	w.Header().Set("Referrer-Policy", "no-referrer")
	if err := a.tmpl.Execute(w, data); err != nil {
		a.logger.Error("watch template execute failed", zap.Error(err))
	}
}

func (a *App) handleStream(w http.ResponseWriter, r *http.Request, token string, download bool) {
	ctx := r.Context()
	claims, _, err := verifyStreamToken(token, a.cfg.StreamSecret)
	if err != nil {
		a.writeTokenError(w, err)
		return
	}

	if !a.mtPool.isAnyReady() {
		a.logger.Warn("MTProto not ready yet, waiting...")
		for i := 0; i < 10; i++ {
			select {
			case <-ctx.Done():
				return
			case <-time.After(1 * time.Second):
			}
			if a.mtPool.isAnyReady() {
				break
			}
		}
		if !a.mtPool.isAnyReady() {
			http.Error(w, "Service starting up, please retry in a moment.", http.StatusServiceUnavailable)
			return
		}
	}

	location, tgSize, api, err := a.mtPool.getFileLocation(ctx, claims.ChannelID, claims.MessageID)
	if err != nil {
		a.logger.Error("getFileLocation failed",
			zap.Int("message_id", claims.MessageID),
			zap.Int64("channel_id", claims.ChannelID),
			zap.Error(err),
		)
		http.Error(w, "Cannot retrieve file from Telegram.", http.StatusBadGateway)
		return
	}

	fileSize := claims.FileSize
	if tgSize > 0 {
		fileSize = tgSize
	}
	if fileSize <= 0 {
		http.Error(w, "File size unavailable.", http.StatusBadGateway)
		return
	}

	start, end := int64(0), fileSize-1
	isRange := false
	rangeHeader := r.Header.Get("Range")
	if rangeHeader != "" && strings.HasPrefix(rangeHeader, "bytes=") {
		rng := strings.TrimPrefix(rangeHeader, "bytes=")
		parts := strings.SplitN(rng, "-", 2)
		if len(parts) == 2 {
			s := strings.TrimSpace(parts[0])
			e := strings.TrimSpace(parts[1])
			var parseErr error
			if s != "" {
				start, parseErr = strconv.ParseInt(s, 10, 64)
			}
			if parseErr == nil && e != "" {
				if s == "" {
					// Suffix byte range: bytes=-500
					suffix, sErr := strconv.ParseInt(e, 10, 64)
					if sErr == nil && suffix > 0 {
						if suffix > fileSize {
							suffix = fileSize
						}
						start = fileSize - suffix
						end = fileSize - 1
					} else {
						parseErr = sErr
					}
				} else {
					end, parseErr = strconv.ParseInt(e, 10, 64)
				}
			}
			if parseErr == nil {
				if end >= fileSize {
					end = fileSize - 1
				}
				if start < 0 || start > end || start >= fileSize {
					w.Header().Set("Content-Range", fmt.Sprintf("bytes */%d", fileSize))
					http.Error(w, "Requested range not satisfiable", http.StatusRequestedRangeNotSatisfiable)
					return
				}
				isRange = true
			}
		}
	}

	disposition := "inline"
	if download {
		disposition = "attachment"
	}
	w.Header().Set("Content-Type", claims.MimeType)
	w.Header().Set("Accept-Ranges", "bytes")
	w.Header().Set("Cache-Control", "no-store")
	w.Header().Set("Referrer-Policy", "no-referrer")
	w.Header().Set("Content-Disposition",
		fmt.Sprintf(`%s; filename="%s"`, disposition, sanitizeName(claims.FileName)))

	contentLength := end - start + 1
	w.Header().Set("Content-Length", strconv.FormatInt(contentLength, 10))

	if isRange {
		w.Header().Set("Content-Range", fmt.Sprintf("bytes %d-%d/%d", start, end, fileSize))
		w.WriteHeader(http.StatusPartialContent)
	} else {
		w.WriteHeader(http.StatusOK)
	}

	if r.Method == http.MethodHead {
		return
	}

	reader := newTgFileReader(ctx, api, a.cfg, location, start, end)
	defer reader.Close()
	if _, err := io.CopyN(w, reader, contentLength); err != nil {
		a.logger.Debug("stream ended", zap.Error(err))
	}
}

// ============================================================
// HELPERS
// ============================================================

func toInternalChannelID(id int64) int64 {
	if id < -1000000000000 {
		return -(id + 1000000000000)
	}
	if id < 0 {
		return -id
	}
	return id
}

func formatSize(b int64) string {
	if b <= 0 {
		return "Unknown"
	}
	const u = 1024
	if b < u {
		return fmt.Sprintf("%d B", b)
	}
	div, exp := int64(u), 0
	for n := b / u; n >= u; n /= u {
		div *= u
		exp++
	}
	return fmt.Sprintf("%.1f %cB", float64(b)/float64(div), "KMGTPE"[exp])
}

const deviceCookieName = "rdid"

func getOrSetDeviceID(w http.ResponseWriter, r *http.Request) string {
	if ck, err := r.Cookie(deviceCookieName); err == nil && ck.Value != "" {
		return ck.Value
	}
	id := uuid.New().String()
	http.SetCookie(w, &http.Cookie{
		Name:     deviceCookieName,
		Value:    id,
		Path:     "/",
		MaxAge:   10 * 365 * 24 * 60 * 60,
		HttpOnly: true,
		Secure:   r.TLS != nil || r.Header.Get("X-Forwarded-Proto") == "https",
		SameSite: http.SameSiteLaxMode,
	})
	return id
}

func sanitizeName(name string) string {
	name = filepath.Base(name)
	name = strings.ReplaceAll(name, `"`, "")
	name = strings.ReplaceAll(name, "\r", "")
	name = strings.ReplaceAll(name, "\n", "")
	if name == "" || name == "." {
		return "file"
	}
	return name
}

func loadWatchTemplate() (*template.Template, error) {
	if tmpl, err := template.ParseFiles("/index.html"); err == nil {
		return tmpl, nil
	}
	return template.ParseFiles("index.html")
}

// ============================================================
// MAIN
// ============================================================

func main() {
	encCfg := zap.NewProductionEncoderConfig()
	encCfg.EncodeTime = zapcore.ISO8601TimeEncoder
	encCfg.EncodeLevel = zapcore.CapitalColorLevelEncoder
	logger, _ := zap.Config{
		Level:            zap.NewAtomicLevelAt(zap.InfoLevel),
		Encoding:         "console",
		EncoderConfig:    encCfg,
		OutputPaths:      []string{"stdout"},
		ErrorOutputPaths: []string{"stderr"},
	}.Build()
	defer logger.Sync() //nolint:errcheck

	logger.Info("RAJ MTProto Stream Server starting...")

	ctx, cancel := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer cancel()

	cfg, err := loadConfig()
	if err != nil {
		logger.Fatal("config error", zap.Error(err))
	}

	tmpl, err := loadWatchTemplate()
	if err != nil {
		logger.Fatal("failed to parse index.html", zap.Error(err))
	}

	mtPool := newMTProtoPool(ctx, cfg.APIID, cfg.APIHash, cfg.BotTokens, logger)
	go func() {
		for i := 0; i < 15; i++ {
			if mtPool.isAnyReady() {
				logger.Info("MTProto ready — large files (up to 4GB+) supported")
				return
			}
			select {
			case <-ctx.Done():
				return
			case <-time.After(1 * time.Second):
			}
		}
		if !mtPool.isAnyReady() {
			logger.Warn("MTProto still connecting — retrying in background")
		}
	}()

	live := newLiveTracker()
	go func() {
		ticker := time.NewTicker(1 * time.Minute)
		defer ticker.Stop()
		for {
			select {
			case <-ctx.Done():
				return
			case <-ticker.C:
				live.Cleanup()
			}
		}
	}()

	app := &App{
		cfg:    cfg,
		mtPool: mtPool,
		live:   live,
		tmpl:   tmpl,
		logger: logger,
	}

	mux := http.NewServeMux()
	mux.HandleFunc("/", app.serveHTTP)

	srv := &http.Server{
		Addr:              cfg.BindHost + ":" + cfg.Port,
		Handler:           mux,
		ReadHeaderTimeout: 15 * time.Second,
		WriteTimeout:      0, // Must be 0 for long video streaming
		IdleTimeout:       120 * time.Second,
	}

	go func() {
		logger.Info("HTTP stream server listening", zap.String("addr", srv.Addr))
		if err := srv.ListenAndServe(); err != nil && !errors.Is(err, http.ErrServerClosed) {
			logger.Fatal("http server error", zap.Error(err))
		}
	}()

	<-ctx.Done()
	logger.Info("shutting down stream server...")
	shutCtx, shutCancel := context.WithTimeout(context.Background(), 15*time.Second)
	defer shutCancel()
	_ = srv.Shutdown(shutCtx)
	logger.Info("bye!")
}
