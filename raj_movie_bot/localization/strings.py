# ---------------------------------------------------------------------------
# Original Creator & Author : Raj Dev (@raj_dev_01) — https://t.me/raj_dev_01
# [ATTRIBUTION NOTICE]      : Licensed under LICENSE (MIT with Attribution).
#                             Keep original copyright & creator credit intact.
# ---------------------------------------------------------------------------

"""Complete translation catalogs for English, Hindi, Bengali, and Assamese."""

from __future__ import annotations

TRANSLATIONS: dict[str, dict[str, str]] = {
    "en": {
        "lang_name": "English",
        # Buttons
        "btn_search": "🔍 Search Movies",
        "btn_trending": "🔥 Trending Movies",
        "btn_top": "⭐ Top Rated Movies",
        "btn_popular": "🎬 Popular Movies",
        "btn_latest": "🆕 Latest Movies",
        "btn_available": "📂 Available Movies",
        "btn_top_searches": "🔥 Top Searches",
        "btn_account": "👤 My Account",
        "btn_my_profile": "👤 My Profile",
        "btn_buy_credits": "💎 Buy Credits / Plans",
        "btn_language_short": "🌐 Language",
        "btn_premium": "💎 Premium Plans",
        "btn_view_premium": "💎 View Premium Plans",
        "btn_history": "🕒 Search History",
        "btn_language": "🌐 Language Settings",
        "btn_help": "❓ Help",
        "btn_font_style": "🔤 Font Style",
        "btn_convert_another": "🔄 Convert Another Text",
        "btn_about": "ℹ️ About",
        "btn_info": "ℹ️ Info",
        "btn_more": "➕ More",
        "btn_movie_group": "🎬 Movie Group",
        "btn_developer": "👨‍💻 Developer",
        "btn_developer_profile": "👤 Developer Profile",
        "btn_admin": "🛡 Admin Panel",
        "btn_back": "⬅️ Back",
        "btn_back_to_menu": "⬅️ Back to Menu",
        "btn_back_to_account": "⬅️ Back to Account",
        "btn_back_to_info": "⬅️ Back to Info",
        "btn_back_to_plans": "⬅️ Back to Plans",
        "btn_back_to_free_credits": "⬅️ Back to Free Credits",
        "btn_home": "🏠 Main Menu",
        "btn_home_short": "🏠 Home",
        "btn_close": "✖️ Close",
        "btn_prev": "◀ Prev",
        "btn_next": "Next ▶",
        "btn_verify_join": "🔄 Verify / Try Again",
        "btn_join_channel": "Join {title}",
        "btn_clear_history": "🗑 Clear History",
        "btn_select_plan": "Select Plan",
        "btn_update_channel": "📢 Update Channel",
        "btn_support_group": "💬 Support Group",
        "btn_get_file": "📥 Get File",
        "btn_get_file_pm": "📩 Get File in Private Chat",
        "btn_request_movie": "📩 Request Movie",
        "btn_request_admin": "📩 Request Admin",
        "btn_request_and_google": "📩 Request & Google",
        "btn_search_google": "🔍 Search on Google",
        "btn_open_google": "🔍 Open Google Search",
        "btn_free_credits": "🎁 Free Credits",
        "btn_invite": "🎁 Invite",
        "btn_bonus": "📅 Bonus",
        "btn_redeem": "🎟 Redeem",
        "btn_info_rules": "ℹ️ Info & Rules",
        "btn_share_invite": "📤 Share Invite Link",
        "btn_topup": "⚡ Search Top-Up",
        "btn_stream_online": "📺 Stream Online",
        "btn_open_stream_player": "📺 Open Stream Player",
        "btn_ive_paid": "✅ I've Paid — Submit Proof",
        "btn_all_quality": "All",
        # Start & Core Screens
        "welcome_greeting": "Welcome, <b>{name}</b>!",
        "welcome_subtitle": "Your complete authorized movie discovery, indexing, and auto-filter ecosystem.",
        "greeting_morning": "GOOD MORNING",
        "greeting_afternoon": "GOOD AFTERNOON",
        "greeting_evening": "GOOD EVENING",
        "greeting_night": "GOOD NIGHT",
        "start_default_body": (
            "<b>🚩 𝐉𝐀𝐈 𝐒𝐇𝐑𝐈 𝐑𝐀𝐌 🚩</b>\n"
            "<b>👋 𝐇𝐞𝐲 {user_name}, {time_greeting} {time_emoji}</b>\n"
            "<b>⚡ 𝐈 𝐚𝐦 {bot_name} — 𝐭𝐡𝐞 𝐦𝐨𝐬𝐭 𝐩𝐨𝐰𝐞𝐫𝐟𝐮𝐥 𝐚𝐮𝐭𝐨-𝐟𝐢𝐥𝐭𝐞𝐫 𝐛𝐨𝐭.</b>"
        ),
        "font_prompt_text": (
            "<b>🔤 Font Style Generator</b>\n\n"
            "Send any text (name, bio, caption, etc.) to convert it into stylish fonts.\n"
            "Send /cancel or tap Back to exit."
        ),
        "font_result_header": (
            "<b>🔤 Stylish Fonts for:</b> <code>{source}</code>\n"
            "<i>Tap any style below to copy instantly.</i>\n"
        ),
        "font_empty_text": "Please send some text (letters or numbers) to convert, or send /cancel.",
        "font_cancelled_text": "Font Style generator closed.",
        "start_bot_status": "• <b>Bot Status:</b> {status}",
        "status_online": "Online",
        "status_maintenance": "Maintenance",
        "start_done_above": "✅ Your file has been sent above.",
        "start_mv_fallback": "Please type the movie name below to search our library.",
        "more_menu_text": (
            "➕ <b>More Options</b>\n\n"
            "Choose a feature below to search, browse, check your account, or get help."
        ),
        "top_searches_text": (
            "🔥 <b>Top Searches</b>\n\n"
            "Pick a category below to explore trending, popular, latest, or top rated movies."
        ),
        # Info & Developer
        "info_title": "<b>ℹ️ Info — {bot_name}</b> (v{bot_version})\n",
        "info_active_operator": "• Active Operator: {owner}",
        "info_database": "• Database: {status}",
        "info_db_online": "Online",
        "info_db_reconnecting": "Reconnecting",
        "info_uptime": "• Uptime: {uptime}",
        "info_creator_footer": (
            "\n👑 <b>Original Creator:</b> {creator_link}\n"
            "<i>Verified original architecture &amp; creator links are listed below. "
            "Tap 👨‍💻 Developer to view the creator photo card.</i>"
        ),
        "developer_card_text": (
            "👨‍💻 <b>Developer — Original Creator</b>\n\n"
            "• Creator: {creator_link}\n"
            "• Bot: <b>{bot_name}</b> v{bot_version}\n\n"
            "⚠️ <b>Disclaimer &amp; License:</b>\n"
            "This Telegram bot is created strictly for educational purposes only. Please do not stream, share, or upload any pirated or copyrighted content. Anyone who does so does it strictly at their own risk.\n\n"
            "This repository is released under the MIT License — anyone is free to use it, just don't forget to give proper credit to the original creator ({creator_link}).\n\n"
            "© 2027 All Rights Reserved."
        ),
        # Search & Delivery
        "search_prompt": "Send any movie title to search (you can include year, quality, or language).\nExample: <code>Inception 2010 1080p hindi</code>",
        "search_no_results": "No indexed files matched <b>{query}</b>.",
        "search_did_you_mean": "Did you mean: <b>{suggestion}</b>?",
        "search_limit_reached": "You have reached your daily search limit ({limit}/day). Upgrade to Premium via /myplan for higher limits.",
        "search_results_header": "Results for <b>{query}</b> ({count} found · Page {page}/{total_pages})",
        "search_filters_label": "Filters: <code>{filters}</code>",
        "search_group_tap_hint": "<i>Tap any file below — it will be sent to your Private Chat (PM).</i>",
        "search_session_expired": "Search session expired. Please search again.",
        "suggestion_expired": "Suggestion expired.",
        "file_sent_pm_toast": "📩 File sent to your Private Chat!",
        "file_sent_pm_group": "📩 File sent to your Private Chat! Tap below to open the bot.",
        "file_start_pm_toast": "Please start the bot in Private Chat first.",
        "file_start_pm_prompt": "Tap below and press <b>Start</b> to receive this file in Private Chat.",
        "file_open_pm_toast": "Please open the bot in Private Chat and press Start.",
        "file_not_found": "Requested file is no longer available in the index.",
        # Discovery & Popular Movies & Movie Card
        "discovery_latest_indexed": "🆕 Latest Indexed Movies",
        "discovery_movies_fallback": "Movies",
        "discovery_page_header": "<b>{heading}</b> · Page {page}",
        "discovery_page_of_header": "<b>{heading}</b> · Page {page}/{total_pages}",
        "discovery_no_movies": "No movies indexed yet. Add an authorized channel to begin.",
        "discovery_no_files": "No files indexed yet.",
        "tmdb_not_configured": "TMDB search is not configured yet. Please send any movie name to search indexed files directly.",
        "tmdb_usage": "Usage: <code>/tmdb Inception</code>\nSend a movie title to view posters and fetch files.",
        "tmdb_no_matches": "No TMDB matches found for <b>{query}</b>.",
        "tmdb_results_header": "<b>🎬 TMDB Results for:</b> <code>{query}</code>",
        "tmdb_invalid_id": "Invalid movie ID.",
        "tmdb_unavailable": "Movie details unavailable.",
        "db_movie_not_found": "Movie not found in database.",
        "getfile_session_expired": "Session expired. Please open the movie again.",
        "getfile_invalid_selection": "Invalid movie selection.",
        "getfile_not_available_alert": "❌ Not available yet. Tap Request Movie to ask the admin.",
        "getfile_selector_header": (
            "📥 <b>Select File / Quality</b>\n"
            "Movie: <b>{title}</b>\n"
            "Found <b>{count}</b> files · Page {page}/{total_pages}"
        ),
        "getfile_selector_expired": "File selector expired. Please tap Get File again.",
        "movie_card_rating": "⭐ Rating: <b>{rating}/10</b>  |  🌐 Lang: <b>{lang}</b>",
        "movie_card_runtime": "⏱ Runtime: <b>{runtime} min</b>",
        "movie_card_genres": "🎭 Genres: {genres}",
        "movie_card_files": "📂 Indexed Files: <b>{count}</b>",
        "movie_card_no_overview": "No overview available.",
        "movie_card_view_tmdb": "View on TMDB",
        # Movie Requests
        "movie_not_found_text": (
            "Sorry, I couldn't find <b>{query}</b> right now. "
            "It probably hasn't been uploaded yet. "
            "Please submit a request below and our admin will check it."
        ),
        "req_session_expired": "Request session expired. Please search the movie name again.",
        "req_duplicate_text": (
            "ℹ️ You've already requested <b>{title}</b> recently. "
            "Our admin has it in the queue and will check it soon!"
        ),
        "req_duplicate_toast": "Already requested recently.",
        "req_submitted_text": (
            "✅ Your request for <b>{title}</b> has been sent to the admin! "
            "We'll try to upload it soon."
        ),
        "req_submitted_toast": "Request sent!",
        "req_error_text": (
            "⚠️ We noted your request for <b>{title}</b>, but couldn't forward it right now. "
            "Please try again shortly."
        ),
        "req_error_toast": "Please try again shortly.",
        # Quota
        "quota_error_text": "⚠️ Unable to verify your daily quota right now. Please try again shortly.",
        "quota_exceeded_text": (
            "⛔ <b>Your free quota has expired.</b>\n"
            "You have used all <b>{limit}/{limit}</b> free requests for today. "
            "Please try again tomorrow (resets at {reset_note}), "
            "or upgrade to a Premium Plan for more daily searches."
        ),
        "quota_expired_toast": "Free quota expired.",
        "try_again_shortly_toast": "Please try again shortly.",
        # Force Sub & Access
        "force_sub_title": "<b>Join Required Channels</b>\n\nPlease join the official channel(s) below to continue using this bot, then tap Verify.",
        "force_sub_verified": "Verification successful. Welcome back!",
        "force_sub_missing": "Please join all required channels before verifying.",
        "maintenance_notice": "The bot is currently under scheduled maintenance. Please check back shortly.",
        "banned_notice": "Your access to this bot has been restricted by an administrator.",
        "blocked_notice": "⛔ Your account has been restricted by an administrator.",
        "rate_limited": "Too many requests. Please wait a few seconds and try again.",
        # Language & Settings & Account & History
        "language_selected": "Language updated to <b>{lang}</b>.",
        "language_prompt": "Choose your preferred language:",
        "lang_unsupported": "Unsupported language.",
        "settings_text": (
            "<b>User Settings</b>\n\n"
            "• Current Language: <b>{lang}</b>\n"
            "• Select a language below to update menus and alerts."
        ),
        "history_empty": "Your search history is empty.",
        "history_cleared": "Search history cleared ({count} entries removed).",
        "history_header": "<b>Search History</b>\n",
        "history_entry": "{idx}. <code>{query}</code> · {count} results",
        "account_title": "<b>My Account</b>\n",
        "account_name": "• Name: <b>{name}</b>",
        "account_username": "• Username: {username}",
        "account_not_set": "Not set",
        "account_user_id": "• User ID: <code>{user_id}</code>",
        "account_plan_tier": "• Plan Tier: <b>{badge}</b>",
        "account_used_today": "• Used Today: <b>{used} / {limit}</b>",
        "account_remaining": "• Remaining: <b>{remaining}</b>",
        "account_extra_balance": "• Extra Top-Up Balance: <b>{balance}</b> searches",
        "account_stream_admin": "• Stream Online: <b>Unlimited (Admin)</b>",
        "account_stream_premium": "• Stream Online: <b>Included</b> (up to {limit}/day · uses daily quota)",
        "account_stream_topup": "• Stream Online: <b>Included</b> (uses Top-Up balance: {balance} left)",
        "account_stream_locked": "• Stream Online: <b>Locked</b> (Premium / Top-Up only)",
        "account_quota_resets": "• Quota Resets: <b>{reset_note}</b>",
        "account_premium_expiry": "• Premium Expiry: <b>{expiry}</b>",
        "account_language": "• Language: <b>{lang}</b>",
        # Advanced My Profile (Credits-Based)
        "profile_title": "<b>👤 My Profile</b>",
        "profile_section_user": "<b>User Details</b>",
        "profile_name": "• Name: <b>{name}</b>",
        "profile_id": "• User ID: <code>{user_id}</code>",
        "profile_lang": "• Language: <b>{lang}</b>",
        "profile_section_credits": "<b>⚡ Credits Status</b>",
        "profile_credits_admin": "• Credits: <b>Unlimited</b> (Admin)",
        "profile_credits_admin_spent": "• Credits Spent Today: <b>{spent}</b>",
        "profile_credits_bar": "<code>{bar}</code> <b>{used}/{limit}</b>",
        "profile_credits_summary": "⚡ Remaining: <b>{remaining}</b> | Spent: <b>{spent}</b>",
        "profile_credits_extra": "🎁 Bonus / Top-Up Credits: <b>{extra}</b>",
        "profile_section_plan": "<b>💎 Plan Status</b>",
        "profile_plan_name": "• Plan: <b>{plan_name}</b>",
        "profile_plan_status_active": "• Status: <b>Active</b> ✅",
        "profile_plan_status_trial": "• Status: <b>🎁 Free Trial Active</b>",
        "profile_plan_status_admin": "• Status: <b>Admin — Unlimited Credits</b> 🛡",
        "profile_plan_status_free": "• Status: <b>Free Plan</b>",
        "profile_plan_status_exhausted": "• Status: <b>Daily Quota Exhausted</b> ⛔",
        "profile_plan_expiry": "• Expiry: <b>{expiry}</b>",
        "profile_plan_time_left": "• Time Left: <b>{time_left}</b>",
        "profile_plan_reset_note": "• Daily Credits Reset: <b>{reset_note}</b>",
        "profile_exhausted_notice": "<i>Your free daily quota has been exhausted. Please come back tomorrow or purchase credits/upgrade to continue.</i>",
        "profile_stream_unlocked": "• Stream Online: <b>Unlocked</b> 📺",
        "profile_stream_topup": "• Stream Online: <b>Unlocked</b> ({extra} bonus credits)",
        "profile_stream_locked": "• Stream Online: <b>Locked</b> (Premium / Top-Up)",
        "plan_name_plan_7d": "Weekly Premium",
        "plan_name_plan_30d": "Monthly Premium",
        "plan_name_plan_90d": "Quarterly Premium",
        "plan_name_plan_180d": "Half-Yearly Premium",
        "plan_name_plan_365d": "Yearly Premium",
        "plan_name_free_trial": "Free Trial",
        "plan_name_free": "Free Plan",
        "plan_name_admin": "Admin — Unlimited",
        # Help
        "help_text": (
            "<b>Help &amp; Commands</b>\n\n"
            "<b>Core</b>\n"
            "/start — Open main menu\n"
            "/help — Help &amp; command list\n"
            "/about — Bot &amp; operator info\n"
            "/developer — Creator profile &amp; license\n\n"
            "<b>Search &amp; Discovery</b>\n"
            "/search &lt;title&gt; — Search indexed movies\n"
            "/top — Top searches hub\n"
            "/trending — Trending movies\n"
            "/latest — Latest releases\n"
            "/tmdb &lt;title&gt; — TMDB movie info\n\n"
            "<b>Account &amp; Plans</b>\n"
            "/account — Profile &amp; daily quota\n"
            "/history — Your search history\n"
            "/language — Change bot language\n"
            "/settings — Personal settings\n"
            "/plans — Premium plans &amp; Top-Up\n"
            "/myplan — View active plan &amp; plans\n\n"
            "<b>Free Credits &amp; Rewards</b>\n"
            "/freecredits — Free credits hub\n"
            "/invite — Invite &amp; earn searches\n"
            "/referral — Referral link &amp; stats\n"
            "/claim — Daily bonus check-in\n"
            "/redeem &lt;code&gt; — Redeem promo code\n\n"
            "<b>Form Cancel</b>\n"
            "/cancel — Cancel active payment/redeem form\n\n"
            "Tip: Just send any movie or web series name in chat with optional filters like <code>1080p</code>, <code>hindi</code>, or <code>2024</code>."
        ),
        "help_admin_text": (
            "\n\n<b>Admin Commands</b>\n"
            "• Panel &amp; Data: /admin, /stats, /exportfiles, /deleteall, /logs\n"
            "• Indexing &amp; Channels: /index, /reindex, /channels, /addchannel, /removechannel, /setforce, /setupdate\n"
            "• Users &amp; Premium: /users, /userinfo, /block, /ban, /unblock, /unban, /deleteuser, /addpremium, /removepremium\n"
            "• Settings &amp; Growth: /maintenance, /setowner, /setwelcome, /setabout, /setprice, /setlimit, /broadcast, /genpromo"
        ),
        "help_owner_text": (
            "\n\n<b>Owner-Only Commands</b>\n"
            "/addadmin · /removeadmin · /backup · /restore · /resetdb"
        ),
        # Free Credits, Invite & Earn, Daily Bonus, Redeem, Info & Rules
        "free_credits_hub_text": (
            "🎁 <b>Free Credits Hub</b>\n\n"
            "Earn extra searches &amp; bonus balance — usable for both <b>Search</b> and <b>Stream Online</b>:\n"
            "• <b>Invite:</b> +{ref_reward} searches per friend's first search\n"
            "• <b>Bonus:</b> {streak_days}-day check-in streak = +{streak_reward} bonus searches\n"
            "• <b>Redeem:</b> Apply promo codes for searches or Premium days\n\n"
            "Pick an option below:"
        ),
        "free_credits_info_text": (
            "ℹ️ <b>Free Credits — Info &amp; Rules</b>\n\n"
            "<b>1. 🎁 Invite &amp; Earn</b>\n"
            "Share your unique link (<code>/invite</code>). When a new user joins and finishes their "
            "first search, you get <b>+{ref_reward} Extra Top-Up Searches</b>. Self-referrals &amp; duplicates are blocked.\n\n"
            "<b>2. 📅 Daily Bonus (7-Day Streak)</b>\n"
            "Claim once per IST day (<code>/claim</code>). Check in <b>{streak_days} consecutive days</b> "
            "to unlock <b>+{streak_reward} Bonus Top-Up Searches</b>. Missing a day resets the streak to Day 1.\n\n"
            "<b>3. 🎟 Promo / Redeem Code</b>\n"
            "Use <code>/redeem CODE</code> or tap <b>Redeem</b>. Codes respect expiry date, max global uses, "
            "and can be redeemed <b>once per user</b>.\n\n"
            "<b>4. 💎 Free vs Premium / Top-Up</b>\n"
            "• <b>Free:</b> {free_limit} searches/day · No Stream Online · {free_del} min file delete\n"
            "• <b>Premium:</b> 15–100/day · Stream Online (1 stream = 1 quota) · {prem_del} min file delete\n"
            "• <b>Top-Up:</b> Never expires at midnight · Unlocks Stream Online (1 stream = 1 balance)"
        ),
        "referral_share_text": "Check out this fast Auto-Filter Bot! Search & stream HD content:",
        "referral_link_unavailable": "<i>Referral link unavailable right now — try again shortly.</i>",
        "referral_screen_text": (
            "🎁 <b>Invite &amp; Earn Free Top-Up Searches</b>\n\n"
            "Share your unique referral link with friends. When a new user joins using your link "
            "and completes their <b>first search</b>, you earn <b>+{reward} Extra Top-Up Searches</b> "
            "(never expire &amp; also unlock Stream Online!).\n\n"
            "🔗 <b>Your Referral Link (tap to copy):</b>\n{link_line}\n\n"
            "• Total Successful Invites: <b>{referral_count}</b>\n"
            "• Total Searches Earned: <b>{referral_earned_searches}</b>\n"
            "• Current Extra Top-Up Balance: <b>{extra_searches}</b> searches\n\n"
            "<i>Self-referrals and duplicate accounts are automatically blocked.</i>"
        ),
        "referral_reward_dm": (
            "🎉 <b>Referral Reward Credited!</b>\n\n"
            "A friend you invited completed their first search!\n"
            "• Added: <b>+{reward} Extra Top-Up Searches</b>\n"
            "• Total Invites: <b>{count}</b>\n"
            "• Extra Top-Up Balance: <b>{balance}</b> searches"
        ),
        "claim_already_text": (
            "📅 <b>Daily Bonus — Already Claimed Today</b>\n\n"
            "• Current Streak: <b>Day {display_streak} / {target}</b>\n"
            "• Extra Top-Up Balance: <b>{balance}</b> searches\n\n"
            "Come back after <b>12:00 AM IST</b> tomorrow to continue your streak!"
        ),
        "claim_completed_text": (
            "🎉 <b>{target}-Day Streak Completed!</b>\n\n"
            "Awesome! You checked in for <b>{target} consecutive days</b> and earned "
            "<b>+{reward} Bonus Top-Up Searches</b> (also usable for Stream Online!).\n\n"
            "• Extra Top-Up Balance: <b>{balance}</b> searches\n"
            "• Next Cycle: Starts fresh at <b>Day 1</b> tomorrow!"
        ),
        "claim_day_text": (
            "✅ <b>Daily Check-In Claimed — Day {display_streak} / {target}</b>\n\n"
            "Keep coming back every day! Check in for <b>{remaining} more day(s)</b> "
            "to unlock your <b>Bonus Top-Up Searches</b> reward.\n\n"
            "• Extra Top-Up Balance: <b>{balance}</b> searches\n"
            "<i>Missing a day resets your streak back to Day 1.</i>"
        ),
        "claim_toast_bonus": "Bonus unlocked!",
        "claim_toast_already": "Already claimed today.",
        "claim_toast_day": "Day {day} claimed!",
        "redeem_prompt_text": (
            "🎟 <b>Redeem Promo Code</b>\n\n"
            "Send your promo code now (e.g., <code>DIWALI10</code>), or use "
            "<code>/redeem CODE</code>.\nSend /cancel to abort."
        ),
        "redeem_cancelled": "Promo code redemption cancelled.",
        "redeem_invalid_input": "Please send a valid promo code text or /cancel.",
        "redeem_ok_premium": (
            "🎉 <b>Promo Code Redeemed: <code>{code}</code></b>\n\n"
            "• Reward: <b>+{rval} Day(s) of Premium</b>\n"
            "• Premium Expiry: <b>{expiry}</b>\n"
            "Enjoy higher daily quota, Stream Online &amp; 220-min file retention!"
        ),
        "redeem_ok_searches": (
            "🎉 <b>Promo Code Redeemed: <code>{code}</code></b>\n\n"
            "• Reward: <b>+{rval} Extra Top-Up Searches</b>\n"
            "• Extra Top-Up Balance: <b>{bal}</b> searches\n"
            "These never expire at midnight IST and also work for Stream Online!"
        ),
        "redeem_err_invalid": "❌ Invalid promo code. Please check the spelling and try again.",
        "redeem_err_expired": "⏳ This promo code has expired.",
        "redeem_err_already": "ℹ️ You have already redeemed this promo code once.",
        "redeem_err_max_uses": "⚠️ This promo code has reached its maximum usage limit.",
        "redeem_err_unavailable": "❌ This promo code is currently unavailable.",
        # Payments, Premium Plans & Top-Up
        "payment_submitted": "Payment request <b>{payment_id}</b> submitted for manual admin review. You will be notified once verified.",
        "payment_pending_note": "Payments are verified manually by administrators and never auto-approved.",
        "plans_header_text": (
            "<b>💎 Premium Subscription Plans (INR ₹)</b>\n\n"
            "Upgrade for higher daily quota, fast direct delivery, priority movie requests, and <b>Stream Online</b>.\n\n"
            "<i>📺 Note: Stream Online is for paid members only (not available for Free users) and counts toward your plan's daily quota (1 stream = 1 quota).</i>\n\n"
            "<i>⏳ Delivered files stay in chat for <b>{prem_del} min</b> (Free: {free_del} min).</i>\n"
        ),
        "topup_header_text": (
            "<b>⚡ Search Top-Up Wallet</b>\n\n"
            "• Extra Top-Up Balance: <b>{balance}</b> searches\n\n"
            "Extra searches never reset at midnight IST, are used after your daily quota ends, and also unlock <b>Stream Online</b> (1 stream = 1 balance).\n"
        ),
        "upi_id_label": "📲 UPI ID: <code>{upi_id}</code>",
        "upi_id_copy_label": "📲 <b>UPI ID (tap to copy):</b> <code>{upi_id}</code>",
        "payment_after_pay_note": (
            "\nAfter paying, tap <b>✅ I've Paid — Submit Proof</b> or reply directly with your "
            "<b>UTR / Transaction Reference ID</b> (screenshot optional).\n"
            "Send /cancel to abort."
        ),
        "payment_caption_body": (
            "💎 <b>{name}</b>\n"
            "• Duration: <b>{days} Days</b>\n"
            "• Exact Amount: <b>{amount}</b> ({per_day})\n\n"
            "<b>Benefits Included:</b>\n"
            "• {limit} Searches/Day\n"
            "• 📺 Stream Online: Up to {limit}/day (uses your daily quota — 1 stream = 1 quota)"
        ),
        "topup_caption_body": (
            "⚡ <b>Search Top-Up — {label}</b>\n"
            "• Searches Credited: <b>{total} searches</b>{bonus_line}\n"
            "• Stream Online: <b>Included</b> (uses 1 extra balance per stream)\n"
            "• Exact Amount: <b>{amount}</b>\n"
            "• Validity: <b>Never expires</b> (used after your daily quota resets)"
        ),
        "topup_bonus_suffix": " (+{bonus} Free bonus)",
        "topup_pack_unavailable": "Top-up pack is unavailable.",
        "topup_pack_not_found": "Top-up pack not found. Please select a pack again.",
        "plan_unavailable": "Plan is unavailable.",
        "plan_not_found": "Plan not found. Please select a plan again.",
        "payproof_topup_prompt": (
            "📤 <b>Submit Payment Proof — {label}</b>\n\n"
            "Exact Amount: <b>{amount}</b>\n"
            "Searches Credited: <b>{total} searches</b>\n"
            "Send your <b>12-digit UTR / Transaction Reference ID</b> or upload a payment screenshot with the UTR in caption.\n"
            "Send /cancel to abort."
        ),
        "payproof_plan_prompt": (
            "📤 <b>Submit Payment Proof — {name}</b>\n\n"
            "Exact Amount: <b>{amount}</b>\n"
            "Send your <b>12-digit UTR / Transaction Reference ID</b> or upload a payment screenshot with the UTR in caption.\n"
            "Send /cancel to abort."
        ),
        "payment_cancelled": "Payment request cancelled.",
        "payment_invalid_input": "Invalid input: {error}\nPlease try again or send /cancel.",
        "voice_guide_premium_caption": "🎧 <b>Premium Plans Voice Guide</b> — suniye kaise milega Stream Online aur Daily Quota!",
        "voice_guide_topup_caption": "🎧 <b>Top-Up Wallet Voice Guide</b> — extra searches kabhi expire nahi hote, Stream Online ke sath!",
        "voice_guide_free_credits_caption": "🎧 <b>Free Credits Voice Guide</b> — suniye kaise kama sakte hain free searches aur bonus!",
        # Stream Online
        "stream_locked_exhausted": (
            "📺 <b>Stream Online Quota Exhausted</b>\n\n"
            "You have used all your available quota/balance for today.\n"
            "Each stream counts as <b>1 quota use</b> (resets at 12:00 AM IST for Premium plans).\n\n"
            "Upgrade to a higher Premium Plan or add a Search Top-Up pack to keep streaming:"
        ),
        "stream_locked_text": (
            "📺 <b>Stream Online (Premium / Top-Up Only)</b>\n\n"
            "Online streaming works with the fast Go MTProto player (up to <b>4GB</b> files, "
            "no password required, PlayIt &amp; VLC support).\n\n"
            "• <b>Not available for Free users.</b>\n"
            "• Included with 💎 <b>Premium Plans</b> (uses your daily quota — 1 stream = 1 quota).\n"
            "• Included with ⚡ <b>Search Top-Up</b> packs (uses 1 extra balance per stream).\n\n"
            "Tap a button below to upgrade and stream instantly:"
        ),
        "stream_ready_text": (
            "📺 <b>Ready to Stream Online</b>\n\n"
            "Title: <b>{title}</b>\n"
            "File: <code>{file_name}</code>\n"
            "Size: <b>{size_label}</b>\n"
            "{balance_line}\n"
            "Tap below to open the high-speed player (works up to 4GB, no password required):"
        ),
        "stream_quota_daily": "Daily Quota Remaining: <b>{remaining} / {daily_limit}</b> (1 quota used)\n",
        "stream_quota_extra": "Extra Top-Up Balance: <b>{extra_searches}</b> searches left (1 balance used)\n",
        "stream_quota_unlimited": "Quota Remaining: <b>Unlimited</b>\n",
        "stream_required_toast": "Premium Plan or Search Top-Up required for Stream Online.",
        "stream_file_not_found": "File not found. Please request the file again.",
        "stream_not_configured": "Stream server is not configured yet. Please contact the admin.",
        "stream_quota_error": "Unable to verify your quota right now. Please try again.",
        "stream_quota_exhausted_toast": "Quota exhausted for Stream Online.",
        "stream_ready_toast": "Stream link ready!",
        # Errors / Auth
        "unauthorized": "You are not authorized to perform this action.",
        "error_generic": "Something went wrong while processing your request. Please try again.",
    },
    "hi": {
        "lang_name": "हिन्दी",
        # Buttons
        "btn_search": "🔍 फिल्में खोजें",
        "btn_trending": "🔥 ट्रेंडिंग फिल्में",
        "btn_top": "⭐ टॉप रेटेड फिल्में",
        "btn_popular": "🎬 लोकप्रिय फिल्में",
        "btn_latest": "🆕 नवीनतम फिल्में",
        "btn_available": "📂 उपलब्ध फिल्में",
        "btn_top_searches": "🔥 टॉप सर्च",
        "btn_account": "👤 मेरा खाता",
        "btn_my_profile": "👤 मेरी प्रोफ़ाइल",
        "btn_buy_credits": "💎 क्रेडिट्स / प्लान खरीदें",
        "btn_language_short": "🌐 भाषा",
        "btn_premium": "💎 प्रीमियम प्लान",
        "btn_view_premium": "💎 प्रीमियम प्लान देखें",
        "btn_history": "🕒 खोज इतिहास",
        "btn_language": "🌐 भाषा सेटिंग्स",
        "btn_help": "❓ सहायता",
        "btn_font_style": "🔤 फ़ॉन्ट स्टाइल",
        "btn_convert_another": "🔄 दूसरा टेक्स्ट बदलें",
        "btn_about": "ℹ️ जानकारी",
        "btn_info": "ℹ️ जानकारी",
        "btn_more": "➕ और विकल्प",
        "btn_movie_group": "🎬 मूवी ग्रुप",
        "btn_developer": "👨‍💻 डेवलपर",
        "btn_developer_profile": "👤 डेवलपर प्रोफ़ाइल",
        "btn_admin": "🛡 एडमिन पैनल",
        "btn_back": "⬅️ पीछे",
        "btn_back_to_menu": "⬅️ मुख्य मेनू पर वापस",
        "btn_back_to_account": "⬅️ खाते पर वापस",
        "btn_back_to_info": "⬅️ जानकारी पर वापस",
        "btn_back_to_plans": "⬅️ प्लान पर वापस",
        "btn_back_to_free_credits": "⬅️ फ़्री क्रेडिट्स पर वापस",
        "btn_home": "🏠 मुख्य मेनू",
        "btn_home_short": "🏠 होम",
        "btn_close": "✖️ बंद करें",
        "btn_prev": "◀ पिछला",
        "btn_next": "अगला ▶",
        "btn_verify_join": "✅ सत्यापित करें",
        "btn_join_channel": "{title} जॉइन करें",
        "btn_clear_history": "🗑 इतिहास साफ़ करें",
        "btn_select_plan": "प्लान चुनें",
        "btn_update_channel": "📢 अपडेट चैनल",
        "btn_support_group": "💬 सपोर्ट ग्रुप",
        "btn_get_file": "📥 फ़ाइल प्राप्त करें",
        "btn_get_file_pm": "📩 प्राइवेट चैट में फ़ाइल लें",
        "btn_request_movie": "📩 मूवी रिक्वेस्ट करें",
        "btn_request_admin": "📩 एडमिन से रिक्वेस्ट करें",
        "btn_request_and_google": "📩 रिक्वेस्ट और Google",
        "btn_search_google": "🔍 Google पर खोजें",
        "btn_open_google": "🔍 Google सर्च खोलें",
        "btn_free_credits": "🎁 फ़्री क्रेडिट्स",
        "btn_invite": "🎁 इनवाइट",
        "btn_bonus": "📅 बोनस",
        "btn_redeem": "🎟 रिडीम",
        "btn_info_rules": "ℹ️ जानकारी और नियम",
        "btn_share_invite": "📤 इनवाइट लिंक शेयर करें",
        "btn_topup": "⚡ सर्च टॉप-अप",
        "btn_stream_online": "📺 ऑनलाइन स्ट्रीम करें",
        "btn_open_stream_player": "📺 स्ट्रीम प्लेयर खोलें",
        "btn_ive_paid": "✅ भुगतान हो गया — प्रूफ़ भेजें",
        "btn_all_quality": "सभी",
        # Start & Core Screens
        "welcome_greeting": "स्वागत है, <b>{name}</b>!",
        "welcome_subtitle": "आपका अधिकृत मूवी खोज, इंडेक्सिंग और ऑटो-फ़िल्टर प्लेटफ़ॉर्म।",
        "greeting_morning": "सुप्रभात",
        "greeting_afternoon": "नमस्कार",
        "greeting_evening": "शुभ संध्या",
        "greeting_night": "शुभ रात्रि",
        "start_default_body": (
            "<b>🚩 जय श्री राम 🚩</b>\n"
            "<b>👋 नमस्ते {user_name}, {time_greeting} {time_emoji}</b>\n"
            "<b>⚡ मैं {bot_name} — सबसे शक्तिशाली ऑटो-फ़िल्टर बॉट हूँ।</b>"
        ),
        "font_prompt_text": (
            "<b>🔤 फ़ॉन्ट स्टाइल जनरेटर</b>\n\n"
            "कोई भी टेक्स्ट (नाम, बायो, कैप्शन आदि) भेजें और उसे स्टाइलिश फ़ॉन्ट में बदलें।\n"
            "बाहर निकलने के लिए /cancel भेजें या Back दबाएं।"
        ),
        "font_result_header": (
            "<b>🔤 स्टाइलिश फ़ॉन्ट्स:</b> <code>{source}</code>\n"
            "<i>कॉपी करने के लिए किसी भी स्टाइल पर टैप करें।</i>\n"
        ),
        "font_empty_text": "कृपया बदलने के लिए कुछ टेक्स्ट (अक्षर या अंक) भेजें, या /cancel भेजें।",
        "font_cancelled_text": "फ़ॉन्ट स्टाइल जनरेटर बंद किया गया।",
        "start_bot_status": "• <b>बॉट स्थिति:</b> {status}",
        "status_online": "ऑनलाइन",
        "status_maintenance": "रखरखाव",
        "start_done_above": "✅ आपकी फ़ाइल ऊपर भेज दी गई है।",
        "start_mv_fallback": "कृपया हमारी लाइब्रेरी में खोजने के लिए नीचे फिल्म का नाम लिखें।",
        "more_menu_text": (
            "➕ <b>और विकल्प</b>\n\n"
            "फिल्में खोजने, ब्राउज़ करने, अपना खाता देखने या सहायता पाने के लिए नीचे से एक विकल्प चुनें।"
        ),
        "top_searches_text": (
            "🔥 <b>टॉप सर्च</b>\n\n"
            "ट्रेंडिंग, लोकप्रिय, नवीनतम या टॉप रेटेड फिल्में देखने के लिए नीचे एक श्रेणी चुनें।"
        ),
        # Info & Developer
        "info_title": "<b>ℹ️ जानकारी — {bot_name}</b> (v{bot_version})\n",
        "info_active_operator": "• सक्रिय ऑपरेटर: {owner}",
        "info_database": "• डेटाबेस: {status}",
        "info_db_online": "ऑनलाइन",
        "info_db_reconnecting": "पुनः कनेक्ट हो रहा है",
        "info_uptime": "• अपटाइम: {uptime}",
        "info_creator_footer": (
            "\n👑 <b>मूल निर्माता:</b> {creator_link}\n"
            "<i>सत्यापित मूल आर्किटेक्चर और निर्माता लिंक नीचे दिए गए हैं। "
            "निर्माता फ़ोटो कार्ड देखने के लिए 👨‍💻 डेवलपर दबाएं।</i>"
        ),
        "developer_card_text": (
            "👨‍💻 <b>डेवलपर — मूल निर्माता</b>\n\n"
            "• निर्माता: {creator_link}\n"
            "• बॉट: <b>{bot_name}</b> v{bot_version}\n\n"
            "⚠️ <b>डिस्क्लेमर और लाइसेंस:</b>\n"
            "यह टेलीग्राम बॉट केवल एजुकेशनल (शैक्षिक) उद्देश्य के लिए बनाया गया है। कृपया इस पर कोई भी पाइरेटेड या कॉपीराइट सामग्री स्ट्रीम या अपलोड न करें। ऐसा करने वाला व्यक्ति पूरी तरह से अपने खुद के जोखिम (रिस्क) पर करेगा।\n\n"
            "यह रिपॉजिटरी MIT लाइसेंस के तहत जारी की गई है — सभी लोग इसका उपयोग कर सकते हैं, बस ओरिजिनल क्रिएटर ({creator_link}) को क्रेडिट देना न भूलें।\n\n"
            "© 2027 All Rights Reserved."
        ),
        # Search & Delivery
        "search_prompt": "किसी भी फिल्म का नाम भेजें (वर्ष, क्वालिटी या भाषा जोड़ सकते हैं)।\nउदाहरण: <code>Inception 2010 1080p hindi</code>",
        "search_no_results": "<b>{query}</b> के लिए कोई इंडेक्स फ़ाइल नहीं मिली।",
        "search_did_you_mean": "क्या आपका मतलब था: <b>{suggestion}</b>?",
        "search_limit_reached": "आपकी दैनिक खोज सीमा ({limit}/दिन) समाप्त हो गई है। अधिक सीमा के लिए /myplan से प्रीमियम लें।",
        "search_results_header": "<b>{query}</b> के परिणाम ({count} मिले · पृष्ठ {page}/{total_pages})",
        "search_filters_label": "फ़िल्टर: <code>{filters}</code>",
        "search_group_tap_hint": "<i>नीचे किसी भी फ़ाइल पर टैप करें — वह आपकी प्राइवेट चैट (PM) में भेजी जाएगी।</i>",
        "search_session_expired": "खोज सत्र समाप्त हो गया। कृपया फिर से खोजें।",
        "suggestion_expired": "सुझाव की समय-सीमा समाप्त हो गई।",
        "file_sent_pm_toast": "📩 फ़ाइल आपकी प्राइवेट चैट में भेज दी गई!",
        "file_sent_pm_group": "📩 फ़ाइल आपकी प्राइवेट चैट में भेज दी गई! बॉट खोलने के लिए नीचे टैप करें।",
        "file_start_pm_toast": "कृपया पहले प्राइवेट चैट में बॉट को Start करें।",
        "file_start_pm_prompt": "प्राइवेट चैट में यह फ़ाइल पाने के लिए नीचे टैप करें और <b>Start</b> दबाएं।",
        "file_open_pm_toast": "कृपया प्राइवेट चैट में बॉट खोलकर Start दबाएं।",
        "file_not_found": "अनुरोधित फ़ाइल अब इंडेक्स में उपलब्ध नहीं है।",
        # Discovery & Popular Movies & Movie Card
        "discovery_latest_indexed": "🆕 नवीनतम इंडेक्स फिल्में",
        "discovery_movies_fallback": "फिल्में",
        "discovery_page_header": "<b>{heading}</b> · पृष्ठ {page}",
        "discovery_page_of_header": "<b>{heading}</b> · पृष्ठ {page}/{total_pages}",
        "discovery_no_movies": "अभी कोई फिल्म इंडेक्स नहीं है। शुरू करने के लिए अधिकृत चैनल जोड़ें।",
        "discovery_no_files": "अभी कोई फ़ाइल इंडेक्स नहीं है।",
        "tmdb_not_configured": "TMDB खोज अभी कॉन्फ़िगर नहीं है। इंडेक्स फ़ाइलें खोजने के लिए सीधे फिल्म का नाम भेजें।",
        "tmdb_usage": "उपयोग: <code>/tmdb Inception</code>\nपोस्टर देखने और फ़ाइलें लेने के लिए फिल्म का नाम भेजें।",
        "tmdb_no_matches": "<b>{query}</b> के लिए TMDB पर कोई परिणाम नहीं मिला।",
        "tmdb_results_header": "<b>🎬 TMDB परिणाम:</b> <code>{query}</code>",
        "tmdb_invalid_id": "अमान्य मूवी आईडी।",
        "tmdb_unavailable": "मूवी विवरण उपलब्ध नहीं है।",
        "db_movie_not_found": "डेटाबेस में मूवी नहीं मिली।",
        "getfile_session_expired": "सत्र समाप्त हो गया। कृपया मूवी फिर से खोलें।",
        "getfile_invalid_selection": "अमान्य मूवी चयन।",
        "getfile_not_available_alert": "❌ अभी उपलब्ध नहीं है। एडमिन से मांगने के लिए मूवी रिक्वेस्ट करें दबाएं।",
        "getfile_selector_header": (
            "📥 <b>फ़ाइल / क्वालिटी चुनें</b>\n"
            "मूवी: <b>{title}</b>\n"
            "कुल <b>{count}</b> फ़ाइलें मिलीं · पृष्ठ {page}/{total_pages}"
        ),
        "getfile_selector_expired": "फ़ाइल चयनकर्ता समाप्त हो गया। कृपया फिर से फ़ाइल प्राप्त करें दबाएं।",
        "movie_card_rating": "⭐ रेटिंग: <b>{rating}/10</b>  |  🌐 भाषा: <b>{lang}</b>",
        "movie_card_runtime": "⏱ अवधि: <b>{runtime} मिनट</b>",
        "movie_card_genres": "🎭 शैली: {genres}",
        "movie_card_files": "📂 उपलब्ध फ़ाइलें: <b>{count}</b>",
        "movie_card_no_overview": "विवरण उपलब्ध नहीं है।",
        "movie_card_view_tmdb": "TMDB पर देखें",
        # Movie Requests
        "movie_not_found_text": (
            "माफ़ कीजिए, मुझे अभी <b>{query}</b> नहीं मिली। "
            "शायद यह अभी अपलोड नहीं हुई है। "
            "कृपया नीचे रिक्वेस्ट भेजें, हमारे एडमिन इसे जल्द जाँचेंगे।"
        ),
        "req_session_expired": "रिक्वेस्ट सत्र समाप्त हो गया। कृपया मूवी का नाम फिर से खोजें।",
        "req_duplicate_text": (
            "ℹ️ आप हाल ही में <b>{title}</b> की रिक्वेस्ट पहले ही भेज चुके हैं। "
            "हमारे एडमिन की कतार में यह है और जल्द ही जाँची जाएगी!"
        ),
        "req_duplicate_toast": "हाल ही में पहले ही रिक्वेस्ट की गई है।",
        "req_submitted_text": (
            "✅ <b>{title}</b> के लिए आपकी रिक्वेस्ट एडमिन को भेज दी गई है! "
            "हम इसे जल्द अपलोड करने की कोशिश करेंगे।"
        ),
        "req_submitted_toast": "रिक्वेस्ट भेज दी गई!",
        "req_error_text": (
            "⚠️ हमने <b>{title}</b> की आपकी रिक्वेस्ट दर्ज कर ली है, पर अभी आगे नहीं भेज सके। "
            "कृपया थोड़ी देर बाद फिर प्रयास करें।"
        ),
        "req_error_toast": "कृपया थोड़ी देर बाद प्रयास करें।",
        # Quota
        "quota_error_text": "⚠️ अभी आपका दैनिक कोटा जाँचा नहीं जा सका। कृपया थोड़ी देर बाद प्रयास करें।",
        "quota_exceeded_text": (
            "⛔ <b>आपका फ़्री कोटा समाप्त हो गया है।</b>\n"
            "आपने आज के सभी <b>{limit}/{limit}</b> फ़्री अनुरोध उपयोग कर लिए हैं। "
            "कृपया कल पुनः प्रयास करें ({reset_note} पर रीसेट होगा), "
            "या अधिक दैनिक खोज के लिए प्रीमियम प्लान लें।"
        ),
        "quota_expired_toast": "फ़्री कोटा समाप्त हो गया।",
        "try_again_shortly_toast": "कृपया थोड़ी देर बाद प्रयास करें।",
        # Force Sub & Access
        "force_sub_title": "<b>आवश्यक चैनल जॉइन करें</b>\n\nबॉट उपयोग जारी रखने के लिए नीचे दिए गए चैनल जॉइन करें और सत्यापित करें दबाएं।",
        "force_sub_verified": "सत्यापन सफल रहा। फिर से स्वागत है!",
        "force_sub_missing": "सत्यापन से पहले कृपया सभी आवश्यक चैनल जॉइन करें।",
        "maintenance_notice": "बॉट अभी रखरखाव मोड में है। कृपया थोड़ी देर बाद पुनः प्रयास करें।",
        "banned_notice": "एडमिनिस्ट्रेटर द्वारा आपका एक्सेस प्रतिबंधित कर दिया गया है।",
        "blocked_notice": "⛔ एडमिनिस्ट्रेटर द्वारा आपका खाता प्रतिबंधित कर दिया गया है।",
        "rate_limited": "बहुत अधिक अनुरोध। कृपया कुछ सेकंड प्रतीक्षा करें।",
        # Language & Settings & Account & History
        "language_selected": "भाषा बदलकर <b>{lang}</b> कर दी गई है।",
        "language_prompt": "अपनी पसंदीदा भाषा चुनें:",
        "lang_unsupported": "असमर्थित भाषा।",
        "settings_text": (
            "<b>उपयोगकर्ता सेटिंग्स</b>\n\n"
            "• वर्तमान भाषा: <b>{lang}</b>\n"
            "• मेनू और अलर्ट बदलने के लिए नीचे भाषा चुनें।"
        ),
        "history_empty": "आपका खोज इतिहास खाली है।",
        "history_cleared": "खोज इतिहास साफ़ किया गया ({count} प्रविष्टियाँ हटाई गईं)।",
        "history_header": "<b>खोज इतिहास</b>\n",
        "history_entry": "{idx}. <code>{query}</code> · {count} परिणाम",
        "account_title": "<b>मेरा खाता</b>\n",
        "account_name": "• नाम: <b>{name}</b>",
        "account_username": "• यूज़रनेम: {username}",
        "account_not_set": "सेट नहीं है",
        "account_user_id": "• यूज़र आईडी: <code>{user_id}</code>",
        "account_plan_tier": "• प्लान टियर: <b>{badge}</b>",
        "account_used_today": "• आज उपयोग किया: <b>{used} / {limit}</b>",
        "account_remaining": "• शेष: <b>{remaining}</b>",
        "account_extra_balance": "• अतिरिक्त टॉप-अप बैलेंस: <b>{balance}</b> सर्च",
        "account_stream_admin": "• स्ट्रीम ऑनलाइन: <b>असीमित (एडमिन)</b>",
        "account_stream_premium": "• स्ट्रीम ऑनलाइन: <b>शामिल</b> ({limit}/दिन तक · दैनिक कोटा उपयोग होगा)",
        "account_stream_topup": "• स्ट्रीम ऑनलाइन: <b>शामिल</b> (टॉप-अप बैलेंस उपयोग होगा: {balance} शेष)",
        "account_stream_locked": "• स्ट्रीम ऑनलाइन: <b>लॉक</b> (केवल प्रीमियम / टॉप-अप)",
        "account_quota_resets": "• कोटा रीसेट: <b>{reset_note}</b>",
        "account_premium_expiry": "• प्रीमियम समाप्ति: <b>{expiry}</b>",
        "account_language": "• भाषा: <b>{lang}</b>",
        # Advanced My Profile (Credits-Based)
        "profile_title": "<b>👤 मेरी प्रोफ़ाइल</b>",
        "profile_section_user": "<b>यूज़र विवरण</b>",
        "profile_name": "• नाम: <b>{name}</b>",
        "profile_id": "• यूज़र आईडी: <code>{user_id}</code>",
        "profile_lang": "• भाषा: <b>{lang}</b>",
        "profile_section_credits": "<b>⚡ क्रेडिट्स स्थिति</b>",
        "profile_credits_admin": "• क्रेडिट्स: <b>अनलिमिटेड</b> (एडमिन)",
        "profile_credits_admin_spent": "• आज खर्च क्रेडिट्स: <b>{spent}</b>",
        "profile_credits_bar": "<code>{bar}</code> <b>{used}/{limit}</b>",
        "profile_credits_summary": "⚡ शेष: <b>{remaining}</b> | खर्च: <b>{spent}</b>",
        "profile_credits_extra": "🎁 बोनस / टॉप-अप क्रेडिट्स: <b>{extra}</b>",
        "profile_section_plan": "<b>💎 प्लान स्थिति</b>",
        "profile_plan_name": "• प्लान: <b>{plan_name}</b>",
        "profile_plan_status_active": "• स्थिति: <b>सक्रिय (Active)</b> ✅",
        "profile_plan_status_trial": "• स्थिति: <b>🎁 फ्री ट्रायल सक्रिय</b>",
        "profile_plan_status_admin": "• स्थिति: <b>एडमिन — अनलिमिटेड क्रेडिट्स</b> 🛡",
        "profile_plan_status_free": "• स्थिति: <b>फ्री प्लान</b>",
        "profile_plan_status_exhausted": "• स्थिति: <b>दैनिक कोटा समाप्त</b> ⛔",
        "profile_plan_expiry": "• समाप्ति: <b>{expiry}</b>",
        "profile_plan_time_left": "• शेष समय: <b>{time_left}</b>",
        "profile_plan_reset_note": "• दैनिक क्रेडिट्स रीसेट: <b>{reset_note}</b>",
        "profile_exhausted_notice": "<i>आपका आज का फ्री दैनिक कोटा समाप्त हो गया है। कृपया कल दोबारा आएं या जारी रखने के लिए क्रेडिट्स खरीदें/प्रीमियम अपग्रेड करें।</i>",
        "profile_stream_unlocked": "• स्ट्रीम ऑनलाइन: <b>अनलॉक</b> 📺",
        "profile_stream_topup": "• स्ट्रीम ऑनलाइन: <b>अनलॉक</b> ({extra} बोनस क्रेडिट्स)",
        "profile_stream_locked": "• स्ट्रीम ऑनलाइन: <b>लॉक</b> (प्रीमियम / टॉप-अप)",
        "plan_name_plan_7d": "साप्ताहिक प्रीमियम",
        "plan_name_plan_30d": "मासिक प्रीमियम",
        "plan_name_plan_90d": "तिमाही प्रीमियम",
        "plan_name_plan_180d": "अर्धवार्षिक प्रीमियम",
        "plan_name_plan_365d": "वार्षिक प्रीमियम",
        "plan_name_free_trial": "फ्री ट्रायल",
        "plan_name_free": "फ्री प्लान",
        "plan_name_admin": "एडमिन — अनलिमिटेड",
        # Help
        "help_text": (
            "<b>सहायता और कमांड</b>\n\n"
            "<b>मुख्य (Core)</b>\n"
            "/start — मुख्य मेनू\n"
            "/help — सहायता और कमांड सूची\n"
            "/about — बॉट और ऑपरेटर जानकारी\n"
            "/developer — निर्माता प्रोफ़ाइल और लाइसेंस\n\n"
            "<b>खोज और डिस्कवरी</b>\n"
            "/search &lt;नाम&gt; — फिल्में खोजें\n"
            "/top — टॉप सर्च हब\n"
            "/trending — ट्रेंडिंग फिल्में\n"
            "/latest — नई रिलीज़\n"
            "/tmdb &lt;नाम&gt; — TMDB मूवी जानकारी\n\n"
            "<b>अकाउंट और प्लान</b>\n"
            "/account — प्रोफ़ाइल और दैनिक कोटा\n"
            "/history — खोज इतिहास\n"
            "/language — भाषा बदलें\n"
            "/settings — व्यक्तिगत सेटिंग्स\n"
            "/plans — प्रीमियम प्लान और टॉप-अप\n"
            "/myplan — अपना प्लान देखें\n\n"
            "<b>फ़्री क्रेडिट्स और रिवॉर्ड्स</b>\n"
            "/freecredits — फ़्री क्रेडिट्स हब\n"
            "/invite — इनवाइट करके सर्च कमाएं\n"
            "/referral — रेफ़रल लिंक और आँकड़े\n"
            "/claim — दैनिक बोनस चेक-इन\n"
            "/redeem &lt;कोड&gt; — प्रोमो कोड रिडीम करें\n\n"
            "<b>फ़ॉर्म रद्द करें</b>\n"
            "/cancel — चल रहा पेमेंट/रिडीम फ़ॉर्म रद्द करें\n\n"
            "टिप: चैट में किसी भी फिल्म या वेब सीरीज़ का नाम <code>1080p</code>, <code>hindi</code>, या <code>2024</code> जैसे फ़िल्टर के साथ भेजें।"
        ),
        "help_admin_text": (
            "\n\n<b>एडमिन कमांड</b>\n"
            "• पैनल और डेटा: /admin, /stats, /exportfiles, /deleteall, /logs\n"
            "• इंडेक्सिंग और चैनल: /index, /reindex, /channels, /addchannel, /removechannel, /setforce, /setupdate\n"
            "• यूज़र और प्रीमियम: /users, /userinfo, /block, /ban, /unblock, /unban, /deleteuser, /addpremium, /removepremium\n"
            "• सेटिंग्स और ग्रोथ: /maintenance, /setowner, /setwelcome, /setabout, /setprice, /setlimit, /broadcast, /genpromo"
        ),
        "help_owner_text": (
            "\n\n<b>केवल ओनर कमांड</b>\n"
            "/addadmin · /removeadmin · /backup · /restore · /resetdb"
        ),
        # Free Credits, Invite & Earn, Daily Bonus, Redeem, Info & Rules
        "free_credits_hub_text": (
            "🎁 <b>फ़्री क्रेडिट्स हब</b>\n\n"
            "अतिरिक्त सर्च और बोनस बैलेंस कमाएं — जो <b>खोज</b> और <b>स्ट्रीम ऑनलाइन</b> दोनों में काम आता है:\n"
            "• <b>इनवाइट:</b> दोस्त की पहली खोज पर +{ref_reward} सर्च\n"
            "• <b>बोनस:</b> {streak_days}-दिन की चेक-इन स्ट्रीक = +{streak_reward} बोनस सर्च\n"
            "• <b>रिडीम:</b> सर्च या प्रीमियम दिनों के लिए प्रोमो कोड लगाएं\n\n"
            "नीचे से एक विकल्प चुनें:"
        ),
        "free_credits_info_text": (
            "ℹ️ <b>फ़्री क्रेडिट्स — जानकारी और नियम</b>\n\n"
            "<b>1. 🎁 इनवाइट और कमाई</b>\n"
            "अपना यूनिक लिंक शेयर करें (<code>/invite</code>)। जब नया उपयोगकर्ता जुड़कर अपनी पहली खोज पूरी करेगा, "
            "तो आपको <b>+{ref_reward} अतिरिक्त टॉप-अप सर्च</b> मिलेंगे। सेल्फ़-रेफरल और डुप्लीकेट ब्लॉक रहते हैं।\n\n"
            "<b>2. 📅 दैनिक बोनस (7-दिन स्ट्रीक)</b>\n"
            "हर IST दिन में एक बार क्लेम करें (<code>/claim</code>)। लगातार <b>{streak_days} दिन</b> चेक-इन करके "
            "<b>+{streak_reward} बोनस टॉप-अप सर्च</b> पाएं। एक दिन छूटने पर स्ट्रीक दिन 1 से फिर शुरू होगी।\n\n"
            "<b>3. 🎟 प्रोमो / रिडीम कोड</b>\n"
            "<code>/redeem CODE</code> का उपयोग करें या <b>रिडीम</b> दबाएं। कोड की समाप्ति तिथि और अधिकतम उपयोग सीमा लागू होती है, "
            "और प्रत्येक उपयोगकर्ता एक कोड <b>सिर्फ़ एक बार</b> रिडीम कर सकता है।\n\n"
            "<b>4. 💎 फ़्री बनाम प्रीमियम / टॉप-अप</b>\n"
            "• <b>फ़्री:</b> {free_limit} सर्च/दिन · स्ट्रीम ऑनलाइन नहीं · {free_del} मिनट में फ़ाइल डिलीट\n"
            "• <b>प्रीमियम:</b> 15–100/दिन · स्ट्रीम ऑनलाइन (1 स्ट्रीम = 1 कोटा) · {prem_del} मिनट में फ़ाइल डिलीट\n"
            "• <b>टॉप-अप:</b> आधी रात को समाप्त नहीं होता · स्ट्रीम ऑनलाइन अनलॉक (1 स्ट्रीम = 1 बैलेंस)"
        ),
        "referral_share_text": "यह तेज़ मूवी बॉट देखें! HD फिल्में खोजें और स्ट्रीम करें:",
        "referral_link_unavailable": "<i>रेफरल लिंक अभी उपलब्ध नहीं है — थोड़ी देर बाद प्रयास करें।</i>",
        "referral_screen_text": (
            "🎁 <b>इनवाइट करें और फ़्री टॉप-अप सर्च कमाएं</b>\n\n"
            "अपना यूनिक रेफरल लिंक दोस्तों के साथ शेयर करें। जब नया उपयोगकर्ता आपके लिंक से जुड़कर "
            "अपनी <b>पहली खोज</b> पूरी करेगा, तो आपको <b>+{reward} अतिरिक्त टॉप-अप सर्च</b> मिलेंगे "
            "(कभी एक्सपायर नहीं होते और स्ट्रीम ऑनलाइन भी अनलॉक करते हैं!)।\n\n"
            "🔗 <b>आपका रेफरल लिंक (कॉपी करने के लिए टैप करें):</b>\n{link_line}\n\n"
            "• कुल सफल इनवाइट: <b>{referral_count}</b>\n"
            "• कुल अर्जित सर्च: <b>{referral_earned_searches}</b>\n"
            "• वर्तमान अतिरिक्त टॉप-अप बैलेंस: <b>{extra_searches}</b> सर्च\n\n"
            "<i>सेल्फ़-रेफरल और डुप्लीकेट खाते स्वतः ब्लॉक कर दिए जाते हैं।</i>"
        ),
        "referral_reward_dm": (
            "🎉 <b>रेफरल इनाम जोड़ दिया गया!</b>\n\n"
            "आपके द्वारा इनवाइट किए गए दोस्त ने अपनी पहली खोज पूरी कर ली!\n"
            "• जोड़ा गया: <b>+{reward} अतिरिक्त टॉप-अप सर्च</b>\n"
            "• कुल इनवाइट: <b>{count}</b>\n"
            "• अतिरिक्त टॉप-अप बैलेंस: <b>{balance}</b> सर्च"
        ),
        "claim_already_text": (
            "📅 <b>दैनिक बोनस — आज पहले ही क्लेम किया जा चुका है</b>\n\n"
            "• वर्तमान स्ट्रीक: <b>दिन {display_streak} / {target}</b>\n"
            "• अतिरिक्त टॉप-अप बैलेंस: <b>{balance}</b> सर्च\n\n"
            "अपनी स्ट्रीक जारी रखने के लिए कल <b>12:00 AM IST</b> के बाद वापस आएं!"
        ),
        "claim_completed_text": (
            "🎉 <b>{target}-दिन की स्ट्रीक पूरी हुई!</b>\n\n"
            "शानदार! आपने लगातार <b>{target} दिन</b> चेक-इन किया और "
            "<b>+{reward} बोनस टॉप-अप सर्च</b> कमाए (स्ट्रीम ऑनलाइन में भी उपयोगी!)।\n\n"
            "• अतिरिक्त टॉप-अप बैलेंस: <b>{balance}</b> सर्च\n"
            "• अगला चक्र: कल <b>दिन 1</b> से नया शुरू होगा!"
        ),
        "claim_day_text": (
            "✅ <b>दैनिक चेक-इन क्लेम हुआ — दिन {display_streak} / {target}</b>\n\n"
            "रोज़ वापस आते रहें! अपना <b>बोनस टॉप-अप सर्च</b> इनाम अनलॉक करने के लिए "
            "<b>{remaining} और दिन</b> चेक-इन करें।\n\n"
            "• अतिरिक्त टॉप-अप बैलेंस: <b>{balance}</b> सर्च\n"
            "<i>एक दिन छूटने पर स्ट्रीक दिन 1 पर रीसेट हो जाएगी।</i>"
        ),
        "claim_toast_bonus": "बोनस अनलॉक हो गया!",
        "claim_toast_already": "आज पहले ही क्लेम किया जा चुका है।",
        "claim_toast_day": "दिन {day} क्लेम हो गया!",
        "redeem_prompt_text": (
            "🎟 <b>प्रोमो कोड रिडीम करें</b>\n\n"
            "अभी अपना प्रोमो कोड भेजें (जैसे: <code>DIWALI10</code>), या "
            "<code>/redeem CODE</code> लिखें।\nरद्द करने के लिए /cancel भेजें।"
        ),
        "redeem_cancelled": "प्रोमो कोड रिडीम प्रक्रिया रद्द कर दी गई।",
        "redeem_invalid_input": "कृपया सही प्रोमो कोड लिखकर भेजें या /cancel करें।",
        "redeem_ok_premium": (
            "🎉 <b>प्रोमो कोड रिडीम हुआ: <code>{code}</code></b>\n\n"
            "• इनाम: <b>+{rval} दिन का प्रीमियम</b>\n"
            "• प्रीमियम समाप्ति: <b>{expiry}</b>\n"
            "अधिक दैनिक कोटा, स्ट्रीम ऑनलाइन और 220-मिनट फ़ाइल रिटेंशन का आनंद लें!"
        ),
        "redeem_ok_searches": (
            "🎉 <b>प्रोमो कोड रिडीम हुआ: <code>{code}</code></b>\n\n"
            "• इनाम: <b>+{rval} अतिरिक्त टॉप-अप सर्च</b>\n"
            "• अतिरिक्त टॉप-अप बैलेंस: <b>{bal}</b> सर्च\n"
            "ये आधी रात IST को समाप्त नहीं होते और स्ट्रीम ऑनलाइन में भी काम करते हैं!"
        ),
        "redeem_err_invalid": "❌ अमान्य प्रोमो कोड। कृपया स्पेलिंग जाँचकर पुनः प्रयास करें।",
        "redeem_err_expired": "⏳ यह प्रोमो कोड समाप्त हो चुका है।",
        "redeem_err_already": "ℹ️ आप यह प्रोमो कोड पहले ही एक बार रिडीम कर चुके हैं।",
        "redeem_err_max_uses": "⚠️ इस प्रोमो कोड की अधिकतम उपयोग सीमा पूरी हो चुकी है।",
        "redeem_err_unavailable": "❌ यह प्रोमो कोड अभी उपलब्ध नहीं है।",
        # Payments, Premium Plans & Top-Up
        "payment_submitted": "भुगतान अनुरोध <b>{payment_id}</b> एडमिन सत्यापन के लिए भेजा गया है। पुष्टि होते ही आपको सूचना मिलेगी।",
        "payment_pending_note": "भुगतान की पुष्टि केवल एडमिन द्वारा मैन्युअल रूप से की जाती है।",
        "plans_header_text": (
            "<b>💎 प्रीमियम सब्सक्रिप्शन प्लान (INR ₹)</b>\n\n"
            "अधिक दैनिक कोटा, तेज़ डायरेक्ट डिलीवरी, प्राथमिकता मूवी रिक्वेस्ट और <b>स्ट्रीम ऑनलाइन</b> के लिए अपग्रेड करें।\n\n"
            "<i>📺 नोट: स्ट्रीम ऑनलाइन केवल पेड सदस्यों के लिए है (फ़्री उपयोगकर्ताओं के लिए उपलब्ध नहीं) और आपके दैनिक कोटा में गिना जाता है (1 स्ट्रीम = 1 कोटा)।</i>\n\n"
            "<i>⏳ भेजी गई फ़ाइलें चैट में <b>{prem_del} मिनट</b> तक रहती हैं (फ़्री: {free_del} मिनट)।</i>\n"
        ),
        "topup_header_text": (
            "<b>⚡ सर्च टॉप-अप वॉलेट</b>\n\n"
            "• अतिरिक्त टॉप-अप बैलेंस: <b>{balance}</b> सर्च\n\n"
            "अतिरिक्त सर्च आधी रात IST को रीसेट नहीं होते, दैनिक कोटा खत्म होने के बाद उपयोग होते हैं और <b>स्ट्रीम ऑनलाइन</b> भी अनलॉक करते हैं (1 स्ट्रीम = 1 बैलेंस)।\n"
        ),
        "upi_id_label": "📲 UPI आईडी: <code>{upi_id}</code>",
        "upi_id_copy_label": "📲 <b>UPI आईडी (कॉपी करने के लिए टैप करें):</b> <code>{upi_id}</code>",
        "payment_after_pay_note": (
            "\nभुगतान के बाद <b>✅ भुगतान हो गया — प्रूफ़ भेजें</b> दबाएं या सीधे अपना "
            "<b>UTR / ट्रांज़ैक्शन रेफ़रेंस आईडी</b> भेजें (स्क्रीनशॉट वैकल्पिक)।\n"
            "रद्द करने के लिए /cancel भेजें।"
        ),
        "payment_caption_body": (
            "💎 <b>{name}</b>\n"
            "• अवधि: <b>{days} दिन</b>\n"
            "• सटीक राशि: <b>{amount}</b> ({per_day})\n\n"
            "<b>शामिल लाभ:</b>\n"
            "• {limit} सर्च/दिन\n"
            "• 📺 स्ट्रीम ऑनलाइन: {limit}/दिन तक (आपका दैनिक कोटा उपयोग होगा — 1 स्ट्रीम = 1 कोटा)"
        ),
        "topup_caption_body": (
            "⚡ <b>सर्च टॉप-अप — {label}</b>\n"
            "• मिलने वाले सर्च: <b>{total} सर्च</b>{bonus_line}\n"
            "• स्ट्रीम ऑनलाइन: <b>शामिल</b> (प्रति स्ट्रीम 1 अतिरिक्त बैलेंस उपयोग होगा)\n"
            "• सटीक राशि: <b>{amount}</b>\n"
            "• वैधता: <b>कभी समाप्त नहीं होता</b> (दैनिक कोटा के बाद उपयोग होगा)"
        ),
        "topup_bonus_suffix": " (+{bonus} फ़्री बोनस)",
        "topup_pack_unavailable": "टॉप-अप पैक उपलब्ध नहीं है।",
        "topup_pack_not_found": "टॉप-अप पैक नहीं मिला। कृपया फिर से पैक चुनें।",
        "plan_unavailable": "प्लान उपलब्ध नहीं है।",
        "plan_not_found": "प्लान नहीं मिला। कृपया फिर से प्लान चुनें।",
        "payproof_topup_prompt": (
            "📤 <b>भुगतान प्रूफ़ भेजें — {label}</b>\n\n"
            "सटीक राशि: <b>{amount}</b>\n"
            "मिलने वाले सर्च: <b>{total} सर्च</b>\n"
            "अपना <b>12-अंकों का UTR / ट्रांज़ैक्शन रेफ़रेंस आईडी</b> भेजें या कैप्शन में UTR लिखकर स्क्रीनशॉट अपलोड करें।\n"
            "रद्द करने के लिए /cancel भेजें।"
        ),
        "payproof_plan_prompt": (
            "📤 <b>भुगतान प्रूफ़ भेजें — {name}</b>\n\n"
            "सटीक राशि: <b>{amount}</b>\n"
            "अपना <b>12-अंकों का UTR / ट्रांज़ैक्शन रेफ़रेंस आईडी</b> भेजें या कैप्शन में UTR लिखकर स्क्रीनशॉट अपलोड करें।\n"
            "रद्द करने के लिए /cancel भेजें।"
        ),
        "payment_cancelled": "भुगतान अनुरोध रद्द कर दिया गया।",
        "payment_invalid_input": "अमान्य इनपुट: {error}\nकृपया पुनः प्रयास करें या /cancel भेजें।",
        "voice_guide_premium_caption": "🎧 <b>प्रीमियम प्लान वॉइस गाइड</b> — सुनिए कैसे मिलेगा स्ट्रीम ऑनलाइन और दैनिक कोटा!",
        "voice_guide_topup_caption": "🎧 <b>टॉप-अप वॉलेट वॉइस गाइड</b> — अतिरिक्त सर्च कभी एक्सपायर नहीं होते, स्ट्रीम ऑनलाइन के साथ!",
        "voice_guide_free_credits_caption": "🎧 <b>फ़्री क्रेडिट्स वॉइस गाइड</b> — सुनिए कैसे कमा सकते हैं फ़्री सर्च और बोनस!",
        # Stream Online
        "stream_locked_exhausted": (
            "📺 <b>स्ट्रीम ऑनलाइन कोटा समाप्त</b>\n\n"
            "आपने आज का अपना सारा उपलब्ध कोटा/बैलेंस उपयोग कर लिया है।\n"
            "प्रत्येक स्ट्रीम <b>1 कोटा उपयोग</b> मानी जाती है (प्रीमियम प्लान के लिए 12:00 AM IST पर रीसेट)।\n\n"
            "स्ट्रीमिंग जारी रखने के लिए बड़ा प्रीमियम प्लान लें या सर्च टॉप-अप जोड़ें:"
        ),
        "stream_locked_text": (
            "📺 <b>स्ट्रीम ऑनलाइन (केवल प्रीमियम / टॉप-अप)</b>\n\n"
            "ऑनलाइन स्ट्रीमिंग तेज़ Go MTProto प्लेयर के साथ काम करती है (<b>4GB</b> तक की फ़ाइलें, "
            "कोई पासवर्ड नहीं, PlayIt और VLC सपोर्ट)।\n\n"
            "• <b>फ़्री उपयोगकर्ताओं के लिए उपलब्ध नहीं।</b>\n"
            "• 💎 <b>प्रीमियम प्लान</b> के साथ शामिल (दैनिक कोटा उपयोग — 1 स्ट्रीम = 1 कोटा)।\n"
            "• ⚡ <b>सर्च टॉप-अप</b> पैक के साथ शामिल (प्रति स्ट्रीम 1 अतिरिक्त बैलेंस उपयोग)।\n\n"
            "तुरंत अपग्रेड और स्ट्रीम करने के लिए नीचे बटन दबाएं:"
        ),
        "stream_ready_text": (
            "📺 <b>स्ट्रीम ऑनलाइन के लिए तैयार</b>\n\n"
            "शीर्षक: <b>{title}</b>\n"
            "फ़ाइल: <code>{file_name}</code>\n"
            "आकार: <b>{size_label}</b>\n"
            "{balance_line}\n"
            "हाई-स्पीड प्लेयर खोलने के लिए नीचे टैप करें (4GB तक, बिना पासवर्ड):"
        ),
        "stream_quota_daily": "दैनिक कोटा शेष: <b>{remaining} / {daily_limit}</b> (1 कोटा उपयोग हुआ)\n",
        "stream_quota_extra": "अतिरिक्त टॉप-अप बैलेंस: <b>{extra_searches}</b> सर्च शेष (1 बैलेंस उपयोग हुआ)\n",
        "stream_quota_unlimited": "शेष कोटा: <b>असीमित</b>\n",
        "stream_required_toast": "स्ट्रीम ऑनलाइन के लिए प्रीमियम प्लान या सर्च टॉप-अप ज़रूरी है।",
        "stream_file_not_found": "फ़ाइल नहीं मिली। कृपया फ़ाइल की फिर से मांग करें।",
        "stream_not_configured": "स्ट्रीम सर्वर अभी कॉन्फ़िगर नहीं है। कृपया एडमिन से संपर्क करें।",
        "stream_quota_error": "अभी आपका कोटा सत्यापित नहीं हो सका। कृपया पुनः प्रयास करें।",
        "stream_quota_exhausted_toast": "स्ट्रीम ऑनलाइन के लिए कोटा समाप्त हो गया।",
        "stream_ready_toast": "स्ट्रीम लिंक तैयार है!",
        # Errors / Auth
        "unauthorized": "आपको इस कार्य की अनुमति नहीं है।",
        "error_generic": "अनुरोध संसाधित करते समय समस्या आई। कृपया पुनः प्रयास करें।",
    },
    "bn": {
        "lang_name": "বাংলা",
        # Buttons
        "btn_search": "🔍 সিনেমা খুঁজুন",
        "btn_trending": "🔥 ট্রেন্ডিং সিনেমা",
        "btn_top": "⭐ টপ রেটেড সিনেমা",
        "btn_popular": "🎬 জনপ্রিয় সিনেমা",
        "btn_latest": "🆕 সর্বশেষ সিনেমা",
        "btn_available": "📂 উপলব্ধ সিনেমা",
        "btn_top_searches": "🔥 টপ সার্চ",
        "btn_account": "👤 আমার অ্যাকাউন্ট",
        "btn_my_profile": "👤 আমার প্রোফাইল",
        "btn_buy_credits": "💎 ক্রেডিট / প্ল্যান কিনুন",
        "btn_language_short": "🌐 ভাষা",
        "btn_premium": "💎 প্রিমিয়াম প্ল্যান",
        "btn_view_premium": "💎 প্রিমিয়াম প্ল্যান দেখুন",
        "btn_history": "🕒 সার্চ ইতিহাস",
        "btn_language": "🌐 ভাষা সেটিংস",
        "btn_help": "❓ সাহায্য",
        "btn_font_style": "🔤 ফন্ট স্টাইল",
        "btn_convert_another": "🔄 অন্য টেক্সট বদলান",
        "btn_about": "ℹ️ সম্পর্কে",
        "btn_info": "ℹ️ তথ্য",
        "btn_more": "➕ আরও",
        "btn_movie_group": "🎬 মুভি গ্রুপ",
        "btn_developer": "👨‍💻 ডেভেলপার",
        "btn_developer_profile": "👤 ডেভেলপার প্রোফাইল",
        "btn_admin": "🛡 অ্যাডমিন প্যানেল",
        "btn_back": "⬅️ পিছনে",
        "btn_back_to_menu": "⬅️ মেনুতে ফিরুন",
        "btn_back_to_account": "⬅️ অ্যাকাউন্টে ফিরুন",
        "btn_back_to_info": "⬅️ তথ্যে ফিরুন",
        "btn_back_to_plans": "⬅️ প্ল্যানে ফিরুন",
        "btn_back_to_free_credits": "⬅️ ফ্রি ক্রেডিটসে ফিরুন",
        "btn_home": "🏠 প্রধান মেনু",
        "btn_home_short": "🏠 হোম",
        "btn_close": "✖️ বন্ধ করুন",
        "btn_prev": "◀ পূর্ববর্তী",
        "btn_next": "পরবর্তী ▶",
        "btn_verify_join": "✅ যাচাই করুন",
        "btn_join_channel": "{title} যোগ দিন",
        "btn_clear_history": "🗑 ইতিহাস মুছুন",
        "btn_select_plan": "প্ল্যান নির্বাচন",
        "btn_update_channel": "📢 আপডেট চ্যানেল",
        "btn_support_group": "💬 সাপোর্ট গ্রুপ",
        "btn_get_file": "📥 ফাইল নিন",
        "btn_get_file_pm": "📩 প্রাইভেট চ্যাটে ফাইল নিন",
        "btn_request_movie": "📩 মুভি রিকোয়েস্ট করুন",
        "btn_request_admin": "📩 অ্যাডমিনকে রিকোয়েস্ট করুন",
        "btn_request_and_google": "📩 রিকোয়েস্ট ও Google",
        "btn_search_google": "🔍 Google-এ খুঁজুন",
        "btn_open_google": "🔍 Google সার্চ খুলুন",
        "btn_free_credits": "🎁 ফ্রি ক্রেডিটস",
        "btn_invite": "🎁 ইনভাইট",
        "btn_bonus": "📅 বোনাস",
        "btn_redeem": "🎟 রিডিম",
        "btn_info_rules": "ℹ️ তথ্য ও নিয়ম",
        "btn_share_invite": "📤 ইনভাইট লিংক শেয়ার করুন",
        "btn_topup": "⚡ সার্চ টপ-আপ",
        "btn_stream_online": "📺 অনলাইন স্ট্রিম",
        "btn_open_stream_player": "📺 স্ট্রিম প্লেয়ার খুলুন",
        "btn_ive_paid": "✅ পেমেন্ট হয়েছে — প্রমাণ দিন",
        "btn_all_quality": "সব",
        # Start & Core Screens
        "welcome_greeting": "স্বাগতম, <b>{name}</b>!",
        "welcome_subtitle": "আপনার অনুমোদিত সিনেমা অনুসন্ধান, ইনডেক্সিং ও অটো-ফিল্টার সিস্টেম।",
        "greeting_morning": "সুপ্রভাত",
        "greeting_afternoon": "শুভ অপরাহ্ণ",
        "greeting_evening": "শুভ সন্ধ্যা",
        "greeting_night": "শুভ রাত্রি",
        "start_default_body": (
            "<b>🚩 জয় শ্রী রাম 🚩</b>\n"
            "<b>👋 হ্যালো {user_name}, {time_greeting} {time_emoji}</b>\n"
            "<b>⚡ আমি {bot_name} — সবচেয়ে শক্তিশালী অটো-ফিল্টার বট।</b>"
        ),
        "font_prompt_text": (
            "<b>🔤 ফন্ট স্টাইল জেনারেটর</b>\n\n"
            "যেকোনো টেক্সট (নাম, বায়ো, ক্যাপশন ইত্যাদি) পাঠান এবং স্টাইলিশ ফন্টে রূপান্তর করুন।\n"
            "বন্ধ করতে /cancel পাঠান বা Back চাপুন।"
        ),
        "font_result_header": (
            "<b>🔤 স্টাইলিশ ফন্ট:</b> <code>{source}</code>\n"
            "<i>কপি করতে নিচের যেকোনো স্টাইলে ট্যাপ করুন।</i>\n"
        ),
        "font_empty_text": "অনুগ্রহ করে রূপান্তরের জন্য কিছু টেক্সট পাঠান, অথবা /cancel পাঠান।",
        "font_cancelled_text": "ফন্ট স্টাইল জেনারেটর বন্ধ করা হয়েছে।",
        "start_bot_status": "• <b>বট স্ট্যাটাস:</b> {status}",
        "status_online": "অনলাইন",
        "status_maintenance": "রক্ষণাবেক্ষণ",
        "start_done_above": "✅ আপনার ফাইল উপরে পাঠানো হয়েছে।",
        "start_mv_fallback": "আমাদের লাইব্রেরিতে খুঁজতে নিচে সিনেমার নাম লিখুন।",
        "more_menu_text": (
            "➕ <b>আরও বিকল্প</b>\n\n"
            "সার্চ করতে, ব্রাউজ করতে, অ্যাকাউন্ট দেখতে বা সাহায্য পেতে নিচের একটি বিকল্প বেছে নিন।"
        ),
        "top_searches_text": (
            "🔥 <b>টপ সার্চ</b>\n\n"
            "ট্রেন্ডিং, জনপ্রিয়, সর্বশেষ বা টপ রেটেড সিনেমা দেখতে একটি বিভাগ বেছে নিন।"
        ),
        # Info & Developer
        "info_title": "<b>ℹ️ তথ্য — {bot_name}</b> (v{bot_version})\n",
        "info_active_operator": "• সক্রিয় অপারেটর: {owner}",
        "info_database": "• ডেটাবেস: {status}",
        "info_db_online": "অনলাইন",
        "info_db_reconnecting": "পুনরায় সংযোগ হচ্ছে",
        "info_uptime": "• আপটাইম: {uptime}",
        "info_creator_footer": (
            "\n👑 <b>মূল নির্মাতা:</b> {creator_link}\n"
            "<i>যাচাইকৃত মূল আর্কিটেকচার ও নির্মাতার লিংক নিচে দেওয়া আছে। "
            "নির্মাতার ফটো কার্ড দেখতে 👨‍💻 ডেভেলপার চাপুন।</i>"
        ),
        "developer_card_text": (
            "👨‍💻 <b>ডেভেলপার — মূল নির্মাতা</b>\n\n"
            "• নির্মাতা: {creator_link}\n"
            "• বট: <b>{bot_name}</b> v{bot_version}\n\n"
            "⚠️ <b>ডিসক্লেইমার ও লাইসেন্স:</b>\n"
            "এই টেলিগ্রাম বটটি শুধুমাত্র শিক্ষামূলক (এডুকেশনাল) উদ্দেশ্যে তৈরি করা হয়েছে। অনুগ্রহ করে এতে কোনো পাইরেটেড বা কপিরাইটযুক্ত কন্টেন্ট স্ট্রিম বা আপলোড করবেন না। কেউ তা করলে তা সম্পূর্ণ নিজ দায়িত্বে করবেন।\n\n"
            "এই রিপোজিটরিটি MIT লাইসেন্সের অধীনে প্রকাশিত — যে কেউ এটি ব্যবহার করতে পারেন, শুধু মূল নির্মাতা ({creator_link})-কে ক্রেডিট দিতে ভুলবেন না।\n\n"
            "© 2027 All Rights Reserved."
        ),
        # Search & Delivery
        "search_prompt": "যেকোনো সিনেমার নাম পাঠান (বছর, কোয়ালিটি বা ভাষা যোগ করতে পারেন)।\nউদাহরণ: <code>Inception 2010 1080p hindi</code>",
        "search_no_results": "<b>{query}</b> এর জন্য কোনো ফাইল পাওয়া যায়নি।",
        "search_did_you_mean": "আপনি কি বোঝাতে চেয়েছেন: <b>{suggestion}</b>?",
        "search_limit_reached": "আপনার দৈনিক সার্চ সীমা ({limit}/দিন) শেষ হয়েছে। /myplan থেকে প্রিমিয়াম নিন।",
        "search_results_header": "<b>{query}</b> এর ফলাফল ({count} টি · পৃষ্ঠা {page}/{total_pages})",
        "search_filters_label": "ফিল্টার: <code>{filters}</code>",
        "search_group_tap_hint": "<i>নিচের যেকোনো ফাইলে ট্যাপ করুন — সেটি আপনার প্রাইভেট চ্যাটে (PM) পাঠানো হবে।</i>",
        "search_session_expired": "সার্চ সেশন মেয়াদোত্তীর্ণ হয়েছে। আবার সার্চ করুন।",
        "suggestion_expired": "সাজেশন মেয়াদোত্তীর্ণ হয়েছে।",
        "file_sent_pm_toast": "📩 ফাইল আপনার প্রাইভেট চ্যাটে পাঠানো হয়েছে!",
        "file_sent_pm_group": "📩 ফাইল আপনার প্রাইভেট চ্যাটে পাঠানো হয়েছে! বট খুলতে নিচে ট্যাপ করুন।",
        "file_start_pm_toast": "অনুগ্রহ করে আগে প্রাইভেট চ্যাটে বটটি Start করুন।",
        "file_start_pm_prompt": "প্রাইভেট চ্যাটে এই ফাইল পেতে নিচে ট্যাপ করে <b>Start</b> চাপুন।",
        "file_open_pm_toast": "অনুগ্রহ করে প্রাইভেট চ্যাটে বট খুলে Start চাপুন।",
        "file_not_found": "অনুরোধকৃত ফাইলটি আর ইনডেক্সে নেই।",
        # Discovery & Popular Movies & Movie Card
        "discovery_latest_indexed": "🆕 সর্বশেষ ইনডেক্স সিনেমা",
        "discovery_movies_fallback": "সিনেমা",
        "discovery_page_header": "<b>{heading}</b> · পৃষ্ঠা {page}",
        "discovery_page_of_header": "<b>{heading}</b> · পৃষ্ঠা {page}/{total_pages}",
        "discovery_no_movies": "এখনও কোনো সিনেমা ইনডেক্স করা হয়নি। শুরু করতে একটি অনুমোদিত চ্যানেল যোগ করুন।",
        "discovery_no_files": "এখনও কোনো ফাইল ইনডেক্স করা হয়নি।",
        "tmdb_not_configured": "TMDB সার্চ এখনও কনফিগার করা হয়নি। সরাসরি সিনেমার নাম পাঠিয়ে ইনডেক্স ফাইল খুঁজুন।",
        "tmdb_usage": "ব্যবহার: <code>/tmdb Inception</code>\nপোস্টার ও ফাইল দেখতে সিনেমার নাম পাঠান।",
        "tmdb_no_matches": "<b>{query}</b> এর জন্য কোনো TMDB ফলাফল পাওয়া যায়নি।",
        "tmdb_results_header": "<b>🎬 TMDB ফলাফল:</b> <code>{query}</code>",
        "tmdb_invalid_id": "অবৈধ মুভি আইডি।",
        "tmdb_unavailable": "মুভির তথ্য উপলব্ধ নয়।",
        "db_movie_not_found": "ডেটাবেসে মুভি পাওয়া যায়নি।",
        "getfile_session_expired": "সেশন শেষ হয়েছে। অনুগ্রহ করে মুভিটি আবার খুলুন।",
        "getfile_invalid_selection": "অবৈধ মুভি নির্বাচন।",
        "getfile_not_available_alert": "❌ এখনও উপলব্ধ নয়। অ্যাডমিনকে জানাতে মুভি রিকোয়েস্ট করুন চাপুন।",
        "getfile_selector_header": (
            "📥 <b>ফাইল / কোয়ালিটি বেছে নিন</b>\n"
            "সিনেমা: <b>{title}</b>\n"
            "মোট <b>{count}</b> টি ফাইল পাওয়া গেছে · পৃষ্ঠা {page}/{total_pages}"
        ),
        "getfile_selector_expired": "ফাইল সিলেক্টর মেয়াদোত্তীর্ণ। আবার ফাইল নিন চাপুন।",
        "movie_card_rating": "⭐ রেটিং: <b>{rating}/10</b>  |  🌐 ভাষা: <b>{lang}</b>",
        "movie_card_runtime": "⏱ দৈর্ঘ্য: <b>{runtime} মিনিট</b>",
        "movie_card_genres": "🎭 ধরন: {genres}",
        "movie_card_files": "📂 উপলব্ধ ফাইল: <b>{count}</b>",
        "movie_card_no_overview": "কোনো বিবরণ উপলব্ধ নয়।",
        "movie_card_view_tmdb": "TMDB-তে দেখুন",
        # Movie Requests
        "movie_not_found_text": (
            "দুঃখিত, এই মুহূর্তে <b>{query}</b> পাওয়া যায়নি। "
            "সম্ভবত এটি এখনও আপলোড করা হয়নি। "
            "নিচে রিকোয়েস্ট পাঠান, আমাদের অ্যাডমিন তা যাচাই করবেন।"
        ),
        "req_session_expired": "রিকোয়েস্ট সেশন শেষ হয়েছে। আবার সিনেমার নাম সার্চ করুন।",
        "req_duplicate_text": (
            "ℹ️ আপনি সম্প্রতি <b>{title}</b> এর রিকোয়েস্ট ইতিমধ্যেই পাঠিয়েছেন। "
            "আমাদের অ্যাডমিন শীঘ্রই এটি যাচাই করবেন!"
        ),
        "req_duplicate_toast": "সম্প্রতি ইতিমধ্যেই রিকোয়েস্ট করা হয়েছে।",
        "req_submitted_text": (
            "✅ <b>{title}</b> এর জন্য আপনার রিকোয়েস্ট অ্যাডমিনকে পাঠানো হয়েছে! "
            "আমরা শীঘ্রই এটি আপলোড করার চেষ্টা করব।"
        ),
        "req_submitted_toast": "রিকোয়েস্ট পাঠানো হয়েছে!",
        "req_error_text": (
            "⚠️ <b>{title}</b> এর জন্য আপনার রিকোয়েস্ট নথিভুক্ত হয়েছে, তবে এই মুহূর্তে ফরোয়ার্ড করা যায়নি। "
            "অনুগ্রহ করে কিছুক্ষণ পরে আবার চেষ্টা করুন।"
        ),
        "req_error_toast": "কিছুক্ষণ পরে আবার চেষ্টা করুন।",
        # Quota
        "quota_error_text": "⚠️ এই মুহূর্তে আপনার দৈনিক কোটা যাচাই করা যায়নি। কিছুক্ষণ পরে চেষ্টা করুন।",
        "quota_exceeded_text": (
            "⛔ <b>আপনার ফ্রি কোটা শেষ হয়ে গেছে।</b>\n"
            "আপনি আজকের সব <b>{limit}/{limit}</b> টি ফ্রি অনুরোধ ব্যবহার করেছেন। "
            "আগামীকাল আবার চেষ্টা করুন ({reset_note} এ রিসেট হবে), "
            "অথবা বেশি সার্চের জন্য প্রিমিয়াম প্ল্যান নিন।"
        ),
        "quota_expired_toast": "ফ্রি কোটা শেষ হয়ে গেছে।",
        "try_again_shortly_toast": "কিছুক্ষণ পরে আবার চেষ্টা করুন।",
        # Force Sub & Access
        "force_sub_title": "<b>প্রয়োজনীয় চ্যানেলে যোগ দিন</b>\n\nবট ব্যবহার চালিয়ে যেতে নিচের চ্যানেলে যোগ দিয়ে যাচাই করুন চাপুন।",
        "force_sub_verified": "যাচাই সফল হয়েছে। আবার স্বাগতম!",
        "force_sub_missing": "যাচাই করার আগে সব প্রয়োজনীয় চ্যানেলে যোগ দিন।",
        "maintenance_notice": "বটটি বর্তমানে রক্ষণাবেক্ষণের অধীনে রয়েছে। অনুগ্রহ করে পরে চেষ্টা করুন।",
        "banned_notice": "অ্যাডমিনিস্ট্রেটর আপনার অ্যাক্সেস সীমিত করেছেন।",
        "blocked_notice": "⛔ অ্যাডমিনিস্ট্রেটর আপনার অ্যাকাউন্ট সীমিত করেছেন।",
        "rate_limited": "অনেক বেশি অনুরোধ। কয়েক সেকেন্ড অপেক্ষা করে আবার চেষ্টা করুন।",
        # Language & Settings & Account & History
        "language_selected": "ভাষা পরিবর্তন করে <b>{lang}</b> করা হয়েছে।",
        "language_prompt": "আপনার পছন্দের ভাষা নির্বাচন করুন:",
        "lang_unsupported": "অসমর্থিত ভাষা।",
        "settings_text": (
            "<b>ব্যবহারকারী সেটিংস</b>\n\n"
            "• বর্তমান ভাষা: <b>{lang}</b>\n"
            "• মেনু ও অ্যালার্ট পরিবর্তন করতে নিচে ভাষা নির্বাচন করুন।"
        ),
        "history_empty": "আপনার সার্চ ইতিহাস খালি।",
        "history_cleared": "সার্চ ইতিহাস মুছে ফেলা হয়েছে ({count} টি এন্ট্রি)।",
        "history_header": "<b>সার্চ ইতিহাস</b>\n",
        "history_entry": "{idx}. <code>{query}</code> · {count} টি ফলাফল",
        "account_title": "<b>আমার অ্যাকাউন্ট</b>\n",
        "account_name": "• নাম: <b>{name}</b>",
        "account_username": "• ইউজারনেম: {username}",
        "account_not_set": "সেট করা নেই",
        "account_user_id": "• ইউজার আইডি: <code>{user_id}</code>",
        "account_plan_tier": "• প্ল্যান টিয়ার: <b>{badge}</b>",
        "account_used_today": "• আজ ব্যবহৃত: <b>{used} / {limit}</b>",
        "account_remaining": "• অবশিষ্ট: <b>{remaining}</b>",
        "account_extra_balance": "• অতিরিক্ত টপ-আপ ব্যালেন্স: <b>{balance}</b> সার্চ",
        "account_stream_admin": "• স্ট্রিম অনলাইন: <b>সীমাহীন (অ্যাডমিন)</b>",
        "account_stream_premium": "• স্ট্রিম অনলাইন: <b>অন্তর্ভুক্ত</b> ({limit}/দিন পর্যন্ত · দৈনিক কোটা ব্যবহৃত হয়)",
        "account_stream_topup": "• স্ট্রিম অনলাইন: <b>অন্তর্ভুক্ত</b> (টপ-আপ ব্যালেন্স ব্যবহৃত হয়: {balance} বাকি)",
        "account_stream_locked": "• স্ট্রিম অনলাইন: <b>লকড</b> (শুধুমাত্র প্রিমিয়াম / টপ-আপ)",
        "account_quota_resets": "• কোটা রিসেট: <b>{reset_note}</b>",
        "account_premium_expiry": "• প্রিমিয়াম মেয়াদ: <b>{expiry}</b>",
        "account_language": "• ভাষা: <b>{lang}</b>",
        # Advanced My Profile (Credits-Based)
        "profile_title": "<b>👤 আমার প্রোফাইল</b>",
        "profile_section_user": "<b>ব্যবহারকারীর তথ্য</b>",
        "profile_name": "• নাম: <b>{name}</b>",
        "profile_id": "• ইউজার আইডি: <code>{user_id}</code>",
        "profile_lang": "• ভাষা: <b>{lang}</b>",
        "profile_section_credits": "<b>⚡ ক্রেডিট স্ট্যাটাস</b>",
        "profile_credits_admin": "• ক্রেডিট: <b>আনলিমিটেড</b> (অ্যাডমিন)",
        "profile_credits_admin_spent": "• আজ ব্যবহৃত ক্রেডিট: <b>{spent}</b>",
        "profile_credits_bar": "<code>{bar}</code> <b>{used}/{limit}</b>",
        "profile_credits_summary": "⚡ অবশিষ্ট: <b>{remaining}</b> | ব্যবহৃত: <b>{spent}</b>",
        "profile_credits_extra": "🎁 বোনাস / টপ-আপ ক্রেডিট: <b>{extra}</b>",
        "profile_section_plan": "<b>💎 প্ল্যান স্ট্যাটাস</b>",
        "profile_plan_name": "• প্ল্যান: <b>{plan_name}</b>",
        "profile_plan_status_active": "• স্ট্যাটাস: <b>সক্রিয় (Active)</b> ✅",
        "profile_plan_status_trial": "• স্ট্যাটাস: <b>🎁 ফ্রি ট্রায়াল সক্রিয়</b>",
        "profile_plan_status_admin": "• স্ট্যাটাস: <b>অ্যাডমিন — আনলিমিটেড ক্রেডিট</b> 🛡",
        "profile_plan_status_free": "• স্ট্যাটাস: <b>ফ্রি প্ল্যান</b>",
        "profile_plan_status_exhausted": "• স্ট্যাটাস: <b>দৈনিক কোটা শেষ</b> ⛔",
        "profile_plan_expiry": "• মেয়াদ শেষ: <b>{expiry}</b>",
        "profile_plan_time_left": "• বাকি সময়: <b>{time_left}</b>",
        "profile_plan_reset_note": "• দৈনিক ক্রেডিট রিসেট: <b>{reset_note}</b>",
        "profile_exhausted_notice": "<i>আপনার আজকের ফ্রি দৈনিক কোটা শেষ হয়ে গেছে। অনুগ্রহ করে আগামীকাল আবার আসুন অথবা চালিয়ে যেতে ক্রেডিট কিনুন/প্ল্যান আপগ্রেড করুন।</i>",
        "profile_stream_unlocked": "• স্ট্রিম অনলাইন: <b>আনলক</b> 📺",
        "profile_stream_topup": "• স্ট্রিম অনলাইন: <b>আনলক</b> ({extra} বোনাস ক্রেডিট)",
        "profile_stream_locked": "• স্ট্রিম অনলাইন: <b>লকড</b> (প্রিমিয়াম / টপ-আপ)",
        "plan_name_plan_7d": "সাপ্তাহিক প্রিমিয়াম",
        "plan_name_plan_30d": "মাসিক প্রিমিয়াম",
        "plan_name_plan_90d": "ত্রৈমাসিক প্রিমিয়াম",
        "plan_name_plan_180d": "ষাণ্মাসিক প্রিমিয়াম",
        "plan_name_plan_365d": "বার্ষিক প্রিমিয়াম",
        "plan_name_free_trial": "ফ্রি ট্রায়াল",
        "plan_name_free": "ফ্রি প্ল্যান",
        "plan_name_admin": "অ্যাডমিন — আনলিমিটেড",
        # Help
        "help_text": (
            "<b>সাহায্য ও কমান্ড</b>\n\n"
            "<b>মূল (Core)</b>\n"
            "/start — প্রধান মেনু\n"
            "/help — সাহায্য ও কমান্ড তালিকা\n"
            "/about — বট ও অপারেটর তথ্য\n"
            "/developer — নির্মাতা প্রোফাইল ও লাইসেন্স\n\n"
            "<b>সার্চ ও ডিসকভারি</b>\n"
            "/search &lt;নাম&gt; — সিনেমা খুঁজুন\n"
            "/top — টপ সার্চ হাব\n"
            "/trending — ট্রেন্ডিং সিনেমা\n"
            "/latest — সর্বশেষ রিলিজ\n"
            "/tmdb &lt;নাম&gt; — TMDB সিনেমার তথ্য\n\n"
            "<b>অ্যাকাউন্ট ও প্ল্যান</b>\n"
            "/account — প্রোফাইল ও দৈনিক কোটা\n"
            "/history — সার্চ ইতিহাস\n"
            "/language — ভাষা পরিবর্তন করুন\n"
            "/settings — ব্যক্তিগত সেটিংস\n"
            "/plans — প্রিমিয়াম প্ল্যান ও টপ-আপ\n"
            "/myplan — আপনার প্ল্যান দেখুন\n\n"
            "<b>ফ্রি ক্রেডিটস ও রিওয়ার্ড</b>\n"
            "/freecredits — ফ্রি ক্রেডিটস হাব\n"
            "/invite — ইনভাইট করে সার্চ আয় করুন\n"
            "/referral — রেফারেল লিংক ও পরিসংখ্যান\n"
            "/claim — দৈনিক বোনাস চেক-ইন\n"
            "/redeem &lt;কোড&gt; — প্রোমো কোড রিডিম করুন\n\n"
            "<b>ফর্ম বাতিল</b>\n"
            "/cancel — চলমান পেমেন্ট/রিডিম ফর্ম বাতিল করুন\n\n"
            "টিপ: চ্যাটে সিনেমার নামের সাথে <code>1080p</code>, <code>hindi</code> বা <code>2024</code> ফিল্টার দিয়ে পাঠান।"
        ),
        "help_admin_text": (
            "\n\n<b>অ্যাডমিন কমান্ড</b>\n"
            "• প্যানেল ও ডেটা: /admin, /stats, /exportfiles, /deleteall, /logs\n"
            "• ইনডেক্সিং ও চ্যানেল: /index, /reindex, /channels, /addchannel, /removechannel, /setforce, /setupdate\n"
            "• ইউজার ও প্রিমিয়াম: /users, /userinfo, /block, /ban, /unblock, /unban, /deleteuser, /addpremium, /removepremium\n"
            "• সেটিংস ও গ্রোথ: /maintenance, /setowner, /setwelcome, /setabout, /setprice, /setlimit, /broadcast, /genpromo"
        ),
        "help_owner_text": (
            "\n\n<b>শুধুমাত্র ওনার কমান্ড</b>\n"
            "/addadmin · /removeadmin · /backup · /restore · /resetdb"
        ),
        # Free Credits, Invite & Earn, Daily Bonus, Redeem, Info & Rules
        "free_credits_hub_text": (
            "🎁 <b>ফ্রি ক্রেডিটস হাব</b>\n\n"
            "অতিরিক্ত সার্চ ও বোনাস ব্যালেন্স আয় করুন — <b>সার্চ</b> ও <b>স্ট্রিম অনলাইন</b> দুটোতেই ব্যবহারযোগ্য:\n"
            "• <b>ইনভাইট:</b> বন্ধুর প্রথম সার্চে +{ref_reward} সার্চ\n"
            "• <b>বোনাস:</b> {streak_days}-দিনের চেক-ইন স্ট্রিক = +{streak_reward} বোনাস সার্চ\n"
            "• <b>রিডিম:</b> সার্চ বা প্রিমিয়াম দিনের জন্য প্রোমো কোড ব্যবহার করুন\n\n"
            "নিচে একটি বিকল্প বেছে নিন:"
        ),
        "free_credits_info_text": (
            "ℹ️ <b>ফ্রি ক্রেডিটস — তথ্য ও নিয়ম</b>\n\n"
            "<b>1. 🎁 ইনভাইট ও আয়</b>\n"
            "আপনার ইউনিক লিংক শেয়ার করুন (<code>/invite</code>)। নতুন ব্যবহারকারী যোগ দিয়ে প্রথম সার্চ শেষ করলে "
            "আপনি পাবেন <b>+{ref_reward} অতিরিক্ত টপ-আপ সার্চ</b>। সেল্ফ-রেফারেল ও ডুপ্লিকেট ব্লক থাকে।\n\n"
            "<b>2. 📅 দৈনিক বোনাস (7-দিন স্ট্রিক)</b>\n"
            "প্রতি IST দিনে একবার ক্লেইম করুন (<code>/claim</code>)। টানা <b>{streak_days} দিন</b> চেক-ইন করলে "
            "<b>+{streak_reward} বোনাস টপ-আপ সার্চ</b> আনলক হবে। একদিন বাদ পড়লে স্ট্রিক দিন 1 থেকে শুরু হবে।\n\n"
            "<b>3. 🎟 প্রোমো / রিডিম কোড</b>\n"
            "<code>/redeem CODE</code> ব্যবহার করুন বা <b>রিডিম</b> চাপুন। মেয়াদ ও সর্বোচ্চ ব্যবহারের সীমা প্রযোজ্য, "
            "এবং প্রতিটি ব্যবহারকারী একটি কোড <b>একবারই</b> রিডিম করতে পারবেন।\n\n"
            "<b>4. 💎 ফ্রি বনাম প্রিমিয়াম / টপ-আপ</b>\n"
            "• <b>ফ্রি:</b> {free_limit} সার্চ/দিন · স্ট্রিম অনলাইন নেই · {free_del} মিনিটে ফাইল ডিলিট\n"
            "• <b>প্রিমিয়াম:</b> 15–100/দিন · স্ট্রিম অনলাইন (1 স্ট্রিম = 1 কোটা) · {prem_del} মিনিটে ফাইল ডিলিট\n"
            "• <b>টপ-আপ:</b> মধ্যরাতে মেয়াদ শেষ হয় না · স্ট্রিম অনলাইন আনলক (1 স্ট্রিম = 1 ব্যালেন্স)"
        ),
        "referral_share_text": "এই দ্রুত মুভি বটটি দেখুন! HD সিনেমা খুঁজুন ও স্ট্রিম করুন:",
        "referral_link_unavailable": "<i>রেফারেল লিংক এখন উপলব্ধ নয় — কিছুক্ষণ পরে চেষ্টা করুন।</i>",
        "referral_screen_text": (
            "🎁 <b>ইনভাইট করুন ও ফ্রি টপ-আপ সার্চ আয় করুন</b>\n\n"
            "আপনার ইউনিক রেফারেল লিংক বন্ধুদের শেয়ার করুন। নতুন কেউ আপনার লিংকে যোগ দিয়ে "
            "তার <b>প্রথম সার্চ</b> সম্পূর্ণ করলে আপনি পাবেন <b>+{reward} অতিরিক্ত টপ-আপ সার্চ</b> "
            "(কখনও মেয়াদ শেষ হয় না ও স্ট্রিম অনলাইনও আনলক করে!)।\n\n"
            "🔗 <b>আপনার রেফারেল লিংক (কপি করতে ট্যাপ করুন):</b>\n{link_line}\n\n"
            "• মোট সফল ইনভাইট: <b>{referral_count}</b>\n"
            "• মোট অর্জিত সার্চ: <b>{referral_earned_searches}</b>\n"
            "• বর্তমান অতিরিক্ত টপ-আপ ব্যালেন্স: <b>{extra_searches}</b> সার্চ\n\n"
            "<i>সেল্ফ-রেফারেল ও ডুপ্লিকেট অ্যাকাউন্ট স্বয়ংক্রিয়ভাবে ব্লক করা হয়।</i>"
        ),
        "referral_reward_dm": (
            "🎉 <b>রেফারেল পুরস্কার যোগ হয়েছে!</b>\n\n"
            "আপনার ইনভাইট করা বন্ধু প্রথম সার্চ শেষ করেছে!\n"
            "• যোগ হয়েছে: <b>+{reward} অতিরিক্ত টপ-আপ সার্চ</b>\n"
            "• মোট ইনভাইট: <b>{count}</b>\n"
            "• অতিরিক্ত টপ-আপ ব্যালেন্স: <b>{balance}</b> সার্চ"
        ),
        "claim_already_text": (
            "📅 <b>দৈনিক বোনাস — আজ আগেই ক্লেইম করেছেন</b>\n\n"
            "• বর্তমান স্ট্রিক: <b>দিন {display_streak} / {target}</b>\n"
            "• অতিরিক্ত টপ-আপ ব্যালেন্স: <b>{balance}</b> সার্চ\n\n"
            "স্ট্রিক চালিয়ে যেতে আগামীকাল <b>12:00 AM IST</b> এর পর আবার আসুন!"
        ),
        "claim_completed_text": (
            "🎉 <b>{target}-দিনের স্ট্রিক সম্পূর্ণ হয়েছে!</b>\n\n"
            "দারুণ! আপনি টানা <b>{target} দিন</b> চেক-ইন করে "
            "<b>+{reward} বোনাস টপ-আপ সার্চ</b> অর্জন করেছেন (স্ট্রিম অনলাইনেও ব্যবহারযোগ্য!)।\n\n"
            "• অতিরিক্ত টপ-আপ ব্যালেন্স: <b>{balance}</b> সার্চ\n"
            "• পরবর্তী চক্র: আগামীকাল <b>দিন 1</b> থেকে নতুন শুরু হবে!"
        ),
        "claim_day_text": (
            "✅ <b>দৈনিক চেক-ইন ক্লেইম হয়েছে — দিন {display_streak} / {target}</b>\n\n"
            "প্রতিদিন ফিরে আসুন! আপনার <b>বোনাস টপ-আপ সার্চ</b> পুরস্কার পেতে আরও "
            "<b>{remaining} দিন</b> চেক-ইন করুন।\n\n"
            "• অতিরিক্ত টপ-আপ ব্যালেন্স: <b>{balance}</b> সার্চ\n"
            "<i>একদিন বাদ পড়লে স্ট্রিক দিন 1 এ রিসেট হয়ে যাবে।</i>"
        ),
        "claim_toast_bonus": "বোনাস আনলক হয়েছে!",
        "claim_toast_already": "আজ আগেই ক্লেইম করেছেন।",
        "claim_toast_day": "দিন {day} ক্লেইম হয়েছে!",
        "redeem_prompt_text": (
            "🎟 <b>প্রোমো কোড রিডিম করুন</b>\n\n"
            "এখনই আপনার প্রোমো কোড পাঠান (যেমন: <code>DIWALI10</code>), অথবা "
            "<code>/redeem CODE</code> লিখুন।\nবাতিল করতে /cancel পাঠান।"
        ),
        "redeem_cancelled": "প্রোমো কোড রিডিম বাতিল করা হয়েছে।",
        "redeem_invalid_input": "অনুগ্রহ করে সঠিক প্রোমো কোড পাঠান অথবা /cancel লিখুন।",
        "redeem_ok_premium": (
            "🎉 <b>প্রোমো কোড রিডিম হয়েছে: <code>{code}</code></b>\n\n"
            "• পুরস্কার: <b>+{rval} দিনের প্রিমিয়াম</b>\n"
            "• প্রিমিয়াম মেয়াদ: <b>{expiry}</b>\n"
            "উচ্চ দৈনিক কোটা, স্ট্রিম অনলাইন ও 220-মিনিট ফাইল রিটেনশন উপভোগ করুন!"
        ),
        "redeem_ok_searches": (
            "🎉 <b>প্রোমো কোড রিডিম হয়েছে: <code>{code}</code></b>\n\n"
            "• পুরস্কার: <b>+{rval} অতিরিক্ত টপ-আপ সার্চ</b>\n"
            "• অতিরিক্ত টপ-আপ ব্যালেন্স: <b>{bal}</b> সার্চ\n"
            "এগুলি মধ্যরাতে IST মেয়াদোত্তীর্ণ হয় না এবং স্ট্রিম অনলাইনেও কাজ করে!"
        ),
        "redeem_err_invalid": "❌ অবৈধ প্রোমো কোড। বানান যাচাই করে আবার চেষ্টা করুন।",
        "redeem_err_expired": "⏳ এই প্রোমো কোডের মেয়াদ শেষ হয়ে গেছে।",
        "redeem_err_already": "ℹ️ আপনি এই প্রোমো কোডটি ইতিমধ্যেই একবার রিডিম করেছেন।",
        "redeem_err_max_uses": "⚠️ এই প্রোমো কোডের সর্বোচ্চ ব্যবহারের সীমা পূর্ণ হয়েছে।",
        "redeem_err_unavailable": "❌ এই প্রোমো কোডটি বর্তমানে উপলব্ধ নয়।",
        # Payments, Premium Plans & Top-Up
        "payment_submitted": "পেমেন্ট অনুরোধ <b>{payment_id}</b> অ্যাডমিন যাচাইয়ের জন্য পাঠানো হয়েছে। যাচাই হলেই আপনাকে জানানো হবে।",
        "payment_pending_note": "পেমেন্ট শুধুমাত্র অ্যাডমিন দ্বারা ম্যানুয়ালি যাচাই করা হয়।",
        "plans_header_text": (
            "<b>💎 প্রিমিয়াম সাবস্ক্রিপশন প্ল্যান (INR ₹)</b>\n\n"
            "বেশি দৈনিক কোটা, দ্রুত ডাইরেক্ট ডেলিভারি, অগ্রাধিকার মুভি রিকোয়েস্ট এবং <b>স্ট্রিম অনলাইন</b> পেতে আপগ্রেড করুন।\n\n"
            "<i>📺 দ্রষ্টব্য: স্ট্রিম অনলাইন শুধুমাত্র পেইড সদস্যদের জন্য (ফ্রি ব্যবহারকারীদের জন্য নয়) এবং দৈনিক কোটা থেকে কাটা হয় (1 স্ট্রিম = 1 কোটা)।</i>\n\n"
            "<i>⏳ পাঠানো ফাইল চ্যাটে <b>{prem_del} মিনিট</b> থাকে (ফ্রি: {free_del} মিনিট)।</i>\n"
        ),
        "topup_header_text": (
            "<b>⚡ সার্চ টপ-আপ ওয়ালেট</b>\n\n"
            "• অতিরিক্ত টপ-আপ ব্যালেন্স: <b>{balance}</b> সার্চ\n\n"
            "অতিরিক্ত সার্চ মধ্যরাতে IST রিসেট হয় না, দৈনিক কোটার পর ব্যবহৃত হয় এবং <b>স্ট্রিম অনলাইন</b> আনলক করে (1 স্ট্রিম = 1 ব্যালেন্স)।\n"
        ),
        "upi_id_label": "📲 UPI আইডি: <code>{upi_id}</code>",
        "upi_id_copy_label": "📲 <b>UPI আইডি (কপি করতে ট্যাপ করুন):</b> <code>{upi_id}</code>",
        "payment_after_pay_note": (
            "\nপেমেন্ট করার পর <b>✅ পেমেন্ট হয়েছে — প্রমাণ দিন</b> চাপুন অথবা সরাসরি আপনার "
            "<b>UTR / ট্রানজ্যাকশন রেফারেন্স আইডি</b> পাঠান (স্ক্রিনশট ঐচ্ছিক)।\n"
            "বাতিল করতে /cancel পাঠান।"
        ),
        "payment_caption_body": (
            "💎 <b>{name}</b>\n"
            "• মেয়াদ: <b>{days} দিন</b>\n"
            "• সঠিক পরিমাণ: <b>{amount}</b> ({per_day})\n\n"
            "<b>সুবিধাসমূহ:</b>\n"
            "• {limit} সার্চ/দিন\n"
            "• 📺 স্ট্রিম অনলাইন: {limit}/দিন পর্যন্ত (দৈনিক কোটা ব্যবহৃত হয় — 1 স্ট্রিম = 1 কোটা)"
        ),
        "topup_caption_body": (
            "⚡ <b>সার্চ টপ-আপ — {label}</b>\n"
            "• প্রাপ্ত সার্চ: <b>{total} সার্চ</b>{bonus_line}\n"
            "• স্ট্রিম অনলাইন: <b>অন্তর্ভুক্ত</b> (প্রতি স্ট্রিমে 1 অতিরিক্ত ব্যালেন্স কাটা হয়)\n"
            "• সঠিক পরিমাণ: <b>{amount}</b>\n"
            "• মেয়াদ: <b>কখনও শেষ হয় না</b> (দৈনিক কোটার পর ব্যবহৃত হয়)"
        ),
        "topup_bonus_suffix": " (+{bonus} ফ্রি বোনাস)",
        "topup_pack_unavailable": "টপ-আপ প্যাক উপলব্ধ নয়।",
        "topup_pack_not_found": "টপ-আপ প্যাক পাওয়া যায়নি। আবার প্যাক বেছে নিন।",
        "plan_unavailable": "প্ল্যান উপলব্ধ নয়।",
        "plan_not_found": "প্ল্যান পাওয়া যায়নি। আবার প্ল্যান বেছে নিন।",
        "payproof_topup_prompt": (
            "📤 <b>পেমেন্ট প্রমাণ জমা দিন — {label}</b>\n\n"
            "সঠিক পরিমাণ: <b>{amount}</b>\n"
            "প্রাপ্ত সার্চ: <b>{total} সার্চ</b>\n"
            "আপনার <b>12-অঙ্কের UTR / ট্রানজ্যাকশন রেফারেন্স আইডি</b> পাঠান অথবা ক্যাপশনে UTR লিখে স্ক্রিনশট আপলোড করুন।\n"
            "বাতিল করতে /cancel পাঠান।"
        ),
        "payproof_plan_prompt": (
            "📤 <b>পেমেন্ট প্রমাণ জমা দিন — {name}</b>\n\n"
            "সঠিক পরিমাণ: <b>{amount}</b>\n"
            "আপনার <b>12-অঙ্কের UTR / ট্রানজ্যাকশন রেফারেন্স আইডি</b> পাঠান অথবা ক্যাপশনে UTR লিখে স্ক্রিনশট আপলোড করুন।\n"
            "বাতিল করতে /cancel পাঠান।"
        ),
        "payment_cancelled": "পেমেন্ট অনুরোধ বাতিল করা হয়েছে।",
        "payment_invalid_input": "অবৈধ ইনপুট: {error}\nআবার চেষ্টা করুন অথবা /cancel পাঠান।",
        "voice_guide_premium_caption": "🎧 <b>প্রিমিয়াম প্ল্যান ভয়েস গাইড</b> — শুনুন কীভাবে পাবেন স্ট্রিম অনলাইন ও দৈনিক কোটা!",
        "voice_guide_topup_caption": "🎧 <b>টপ-আপ ওয়ালেট ভয়েস গাইড</b> — অতিরিক্ত সার্চ কখনও শেষ হয় না, স্ট্রিম অনলাইনসহ!",
        "voice_guide_free_credits_caption": "🎧 <b>ফ্রি ক্রেডিটস ভয়েস গাইড</b> — শুনুন কীভাবে ফ্রি সার্চ ও বোনাস আয় করবেন!",
        # Stream Online
        "stream_locked_exhausted": (
            "📺 <b>স্ট্রিম অনলাইন কোটা শেষ</b>\n\n"
            "আপনি আজকের সব উপলব্ধ কোটা/ব্যালেন্স ব্যবহার করে ফেলেছেন।\n"
            "প্রতিটি স্ট্রিম <b>1 কোটা ব্যবহার</b> হিসেবে ধরা হয় (প্রিমিয়াম প্ল্যানে 12:00 AM IST রিসেট)।\n\n"
            "স্ট্রিমিং চালিয়ে যেতে বড় প্রিমিয়াম প্ল্যান নিন বা সার্চ টপ-আপ যোগ করুন:"
        ),
        "stream_locked_text": (
            "📺 <b>স্ট্রিম অনলাইন (শুধুমাত্র প্রিমিয়াম / টপ-আপ)</b>\n\n"
            "দ্রুত Go MTProto প্লেয়ারে অনলাইন স্ট্রিমিং চলে (<b>4GB</b> পর্যন্ত ফাইল, "
            "পাসওয়ার্ড লাগে না, PlayIt ও VLC সাপোর্ট)।\n\n"
            "• <b>ফ্রি ব্যবহারকারীদের জন্য উপলব্ধ নয়।</b>\n"
            "• 💎 <b>প্রিমিয়াম প্ল্যান</b> এ অন্তর্ভুক্ত (দৈনিক কোটা ব্যবহার — 1 স্ট্রিম = 1 কোটা)।\n"
            "• ⚡ <b>সার্চ টপ-আপ</b> প্যাকে অন্তর্ভুক্ত (প্রতি স্ট্রিমে 1 অতিরিক্ত ব্যালেন্স ব্যবহার)।\n\n"
            "সাথে সাথে আপগ্রেড ও স্ট্রিম করতে নিচে ট্যাপ করুন:"
        ),
        "stream_ready_text": (
            "📺 <b>অনলাইন স্ট্রিমের জন্য প্রস্তুত</b>\n\n"
            "শিরোনাম: <b>{title}</b>\n"
            "ফাইল: <code>{file_name}</code>\n"
            "আকার: <b>{size_label}</b>\n"
            "{balance_line}\n"
            "হাই-স্পিড প্লেয়ার খুলতে নিচে ট্যাপ করুন (4GB পর্যন্ত, পাসওয়ার্ড ছাড়া):"
        ),
        "stream_quota_daily": "দৈনিক কোটা বাকি: <b>{remaining} / {daily_limit}</b> (1 কোটা ব্যবহৃত)\n",
        "stream_quota_extra": "অতিরিক্ত টপ-আপ ব্যালেন্স: <b>{extra_searches}</b> সার্চ বাকি (1 ব্যালেন্স ব্যবহৃত)\n",
        "stream_quota_unlimited": "বাকি কোটা: <b>সীমাহীন</b>\n",
        "stream_required_toast": "স্ট্রিম অনলাইনের জন্য প্রিমিয়াম প্ল্যান বা সার্চ টপ-আপ প্রয়োজন।",
        "stream_file_not_found": "ফাইল পাওয়া যায়নি। আবার অনুরোধ করুন।",
        "stream_not_configured": "স্ট্রিম সার্ভার এখনও কনফিগার করা হয়নি। অ্যাডমিনের সাথে যোগাযোগ করুন।",
        "stream_quota_error": "এখন আপনার কোটা যাচাই করা যায়নি। আবার চেষ্টা করুন।",
        "stream_quota_exhausted_toast": "স্ট্রিম অনলাইনের কোটা শেষ হয়ে গেছে।",
        "stream_ready_toast": "স্ট্রিম লিংক প্রস্তুত!",
        # Errors / Auth
        "unauthorized": "এই কাজটি করার অনুমতি আপনার নেই।",
        "error_generic": "একটি ত্রুটি ঘটেছে। অনুগ্রহ করে আবার চেষ্টা করুন।",
    },
    "as": {
        "lang_name": "অসমীয়া",
        # Buttons
        "btn_search": "🔍 চিনেমা বিচাৰক",
        "btn_trending": "🔥 ট্ৰেণ্ডিং চিনেমা",
        "btn_top": "⭐ টপ ৰেটেড চিনেমা",
        "btn_popular": "🎬 জনপ্ৰিয় চিনেমা",
        "btn_latest": "🆕 শেহতীয়া চিনেমা",
        "btn_available": "📂 উপলব্ধ চিনেমা",
        "btn_top_searches": "🔥 টপ অনুসন্ধান",
        "btn_account": "👤 মোৰ একাউণ্ট",
        "btn_my_profile": "👤 মোৰ প্ৰফাইল",
        "btn_buy_credits": "💎 ক্ৰেডিট / প্লেন কিনক",
        "btn_language_short": "🌐 ভাষা",
        "btn_premium": "💎 প্ৰিমিয়াম প্লেন",
        "btn_view_premium": "💎 প্ৰিমিয়াম প্লেন চাওক",
        "btn_history": "🕒 অনুসন্ধান ইতিহাস",
        "btn_language": "🌐 ভাষা ছেটিংছ",
        "btn_help": "❓ সহায়",
        "btn_font_style": "🔤 ফণ্ট ষ্টাইল",
        "btn_convert_another": "🔄 আন টেক্সট সলনি কৰক",
        "btn_about": "ℹ️ বিষয়ে",
        "btn_info": "ℹ️ তথ্য",
        "btn_more": "➕ অধিক",
        "btn_movie_group": "🎬 মুভি গ্ৰুপ",
        "btn_developer": "👨‍💻 ডেভেলপাৰ",
        "btn_developer_profile": "👤 ডেভেলপাৰ প্ৰফাইল",
        "btn_admin": "🛡 এডমিন পেনেল",
        "btn_back": "⬅️ পিছুৱাওক",
        "btn_back_to_menu": "⬅️ মুখ্য মেনুলৈ ঘূৰক",
        "btn_back_to_account": "⬅️ একাউণ্টলৈ ঘূৰক",
        "btn_back_to_info": "⬅️ তথ্যলৈ ঘূৰক",
        "btn_back_to_plans": "⬅️ প্লেনলৈ ঘূৰক",
        "btn_back_to_free_credits": "⬅️ ফ্ৰী ক্ৰেডিটছলৈ ঘূৰক",
        "btn_home": "🏠 মুখ্য মেনু",
        "btn_home_short": "🏠 হোম",
        "btn_close": "✖️ বন্ধ কৰক",
        "btn_prev": "◀ পূৰ্বৱৰ্তী",
        "btn_next": "পৰৱৰ্তী ▶",
        "btn_verify_join": "✅ সত্যাপন কৰক",
        "btn_join_channel": "{title} যোগ দিয়ক",
        "btn_clear_history": "🗑 ইতিহাস মচক",
        "btn_select_plan": "প্লেন বাছনি কৰক",
        "btn_update_channel": "📢 আপডেট চেনেল",
        "btn_support_group": "💬 চাপৰ্ট গ্ৰুপ",
        "btn_get_file": "📥 ফাইল লওক",
        "btn_get_file_pm": "📩 প্ৰাইভেট চেটত ফাইল লওক",
        "btn_request_movie": "📩 মুভি ৰিকুৱেষ্ট কৰক",
        "btn_request_admin": "📩 এডমিনক ৰিকুৱেষ্ট কৰক",
        "btn_request_and_google": "📩 ৰিকুৱেষ্ট আৰু Google",
        "btn_search_google": "🔍 Google-ত বিচাৰক",
        "btn_open_google": "🔍 Google ছাৰ্চ খোলক",
        "btn_free_credits": "🎁 ফ্ৰী ক্ৰেডিটছ",
        "btn_invite": "🎁 ইনভাইট",
        "btn_bonus": "📅 বনাছ",
        "btn_redeem": "🎟 ৰিডিম",
        "btn_info_rules": "ℹ️ তথ্য আৰু নিয়ম",
        "btn_share_invite": "📤 ইনভাইট লিংক শ্বেয়াৰ কৰক",
        "btn_topup": "⚡ চাৰ্চ টপ-আপ",
        "btn_stream_online": "📺 অনলাইন ষ্ট্ৰীম",
        "btn_open_stream_player": "📺 ষ্ট্ৰীম প্লেয়াৰ খোলক",
        "btn_ive_paid": "✅ পেমেণ্ট হ'ল — প্ৰমাণ পঠিয়াওক",
        "btn_all_quality": "সকলো",
        # Start & Core Screens
        "welcome_greeting": "স্বাগতম, <b>{name}</b>!",
        "welcome_subtitle": "আপোনাৰ অনুমোদিত চিনেমা অনুসন্ধান, ইণ্ডেক্সিং আৰু অটো-ফিল্টাৰ ব্যৱস্থা।",
        "greeting_morning": "সুপ্ৰভাত",
        "greeting_afternoon": "শুভ আবেলি",
        "greeting_evening": "শুভ সন্ধিয়া",
        "greeting_night": "শুভ ৰাত্ৰি",
        "start_default_body": (
            "<b>🚩 জয় শ্ৰী ৰাম 🚩</b>\n"
            "<b>👋 নমস্কাৰ {user_name}, {time_greeting} {time_emoji}</b>\n"
            "<b>⚡ মই {bot_name} — আটাইতকৈ শক্তিশালী অটো-ফিল্টাৰ বট।</b>"
        ),
        "font_prompt_text": (
            "<b>🔤 ফণ্ট ষ্টাইল জেনেৰেটৰ</b>\n\n"
            "যিকোনো টেক্সট (নাম, বায়', কেপচন আদি) পঠিয়াওক আৰু ষ্টাইলিছ ফণ্টলৈ ৰূপান্তৰ কৰক।\n"
            "বন্ধ কৰিবলৈ /cancel পঠিয়াওক বা Back টিপক।"
        ),
        "font_result_header": (
            "<b>🔤 ষ্টাইলিছ ফণ্টসমূহ:</b> <code>{source}</code>\n"
            "<i>কপি কৰিবলৈ তলৰ যিকোনো ষ্টাইলত টেপ কৰক।</i>\n"
        ),
        "font_empty_text": "অনুগ্ৰহ কৰি ৰূপান্তৰ কৰিবলৈ কিছু টেক্সট পঠিয়াওক, নতুবা /cancel পঠিয়াওক।",
        "font_cancelled_text": "ফণ্ট ষ্টাইল জেনেৰেটৰ বন্ধ কৰা হৈছে।",
        "start_bot_status": "• <b>বট স্থিতি:</b> {status}",
        "status_online": "অনলাইন",
        "status_maintenance": "মেইণ্টেনেন্স",
        "start_done_above": "✅ আপোনাৰ ফাইল ওপৰত পঠিওৱা হৈছে।",
        "start_mv_fallback": "আমাৰ লাইব্ৰেৰীত বিচাৰিবলৈ তলত চিনেমাৰ নাম লিখক।",
        "more_menu_text": (
            "➕ <b>অধিক বিকল্প</b>\n\n"
            "অনুসন্ধান কৰিবলৈ, ব্ৰাউজ কৰিবলৈ, একাউণ্ট চাবলৈ বা সহায় পাবলৈ তলৰ এটা বিকল্প বাছনি কৰক।"
        ),
        "top_searches_text": (
            "🔥 <b>টপ অনুসন্ধান</b>\n\n"
            "ট্ৰেণ্ডিং, জনপ্ৰিয়, শেহতীয়া বা টপ ৰেটেড চিনেমা চাবলৈ তলৰ এটা শ্ৰেণী বাছনি কৰক।"
        ),
        # Info & Developer
        "info_title": "<b>ℹ️ তথ্য — {bot_name}</b> (v{bot_version})\n",
        "info_active_operator": "• সক্ৰিয় অপাৰেটৰ: {owner}",
        "info_database": "• ডাটাবেছ: {status}",
        "info_db_online": "অনলাইন",
        "info_db_reconnecting": "পুনৰ সংযোগ হৈ আছে",
        "info_uptime": "• আপটাইম: {uptime}",
        "info_creator_footer": (
            "\n👑 <b>মূল নিৰ্মাতা:</b> {creator_link}\n"
            "<i>সত্যাপিত মূল আৰ্কিটেকচাৰ আৰু নিৰ্মাতাৰ লিংক তলত দিয়া আছে। "
            "নিৰ্মাতাৰ ফটো কাৰ্ড চাবলৈ 👨‍💻 ডেভেলপাৰ টিপক।</i>"
        ),
        "developer_card_text": (
            "👨‍💻 <b>ডেভেলপাৰ — মূল নিৰ্মাতা</b>\n\n"
            "• নিৰ্মাতা: {creator_link}\n"
            "• বট: <b>{bot_name}</b> v{bot_version}\n\n"
            "⚠️ <b>ডিছক্লেইমাৰ আৰু লাইচেন্স:</b>\n"
            "এই টেলিগ্ৰাম বটটো কেৱল শৈক্ষিক (এডুকেচনেল) উদ্দেশ্যেহে নিৰ্মাণ কৰা হৈছে। অনুগ্ৰহ কৰি ইয়াত কোনো পাইৰেটেড বা কপিৰাইটযুক্ত সমল ষ্ট্ৰীম বা আপলোড নকৰিব। যদি কোনোবাই কৰে, সেয়া সম্পূৰ্ণ নিজৰ দায়িত্বত কৰিব লাগিব।\n\n"
            "এই ৰিপ'জিটৰীটো MIT লাইচেন্সৰ অধীনত মুকলি কৰা হৈছে — যিকোনো লোকে ইয়াক ব্যৱহাৰ কৰিব পাৰে, কেৱল মূল নিৰ্মাতা ({creator_link})-ক ক্ৰেডিট দিবলৈ নাপাহৰিব।\n\n"
            "© 2027 All Rights Reserved."
        ),
        # Search & Delivery
        "search_prompt": "যিকোনো চিনেমাৰ নাম পঠিয়াওক (বছৰ, কোৱালিটি বা ভাষা যোগ কৰিব পাৰে)।\nউদাহৰণ: <code>Inception 2010 1080p hindi</code>",
        "search_no_results": "<b>{query}</b>ৰ বাবে কোনো ফাইল পোৱা নগ'ল।",
        "search_did_you_mean": "আপুনি বুজাব বিচাৰিছে নেকি: <b>{suggestion}</b>?",
        "search_limit_reached": "আপোনাৰ দৈনিক অনুসন্ধান সীমা ({limit}/দিন) শেষ হৈছে। /myplan ৰ পৰা প্ৰিমিয়াম লওক।",
        "search_results_header": "<b>{query}</b>ৰ ফলাফল ({count}টা · পৃষ্ঠা {page}/{total_pages})",
        "search_filters_label": "ফিল্টাৰ: <code>{filters}</code>",
        "search_group_tap_hint": "<i>তলৰ যিকোনো ফাইলত টিপক — সেয়া আপোনাৰ প্ৰাইভেট চেটত (PM) পঠিওৱা হ'ব।</i>",
        "search_session_expired": "অনুসন্ধান ছেছন শেষ হৈছে। অনুগ্ৰহ কৰি পুনৰ বিচাৰক।",
        "suggestion_expired": "পৰামৰ্শৰ সময় শেষ হৈছে।",
        "file_sent_pm_toast": "📩 ফাইল আপোনাৰ প্ৰাইভেট চেটত পঠিওৱা হৈছে!",
        "file_sent_pm_group": "📩 ফাইল আপোনাৰ প্ৰাইভেট চেটত পঠিওৱা হৈছে! বট খুলিবলৈ তলত টিপক।",
        "file_start_pm_toast": "অনুগ্ৰহ কৰি আগতে প্ৰাইভেট চেটত বটটো Start কৰক।",
        "file_start_pm_prompt": "প্ৰাইভেট চেটত এই ফাইল পাবলৈ তলত টিপি <b>Start</b> দিয়ক।",
        "file_open_pm_toast": "অনুগ্ৰহ কৰি প্ৰাইভেট চেটত বট খুলি Start টিপক।",
        "file_not_found": "অনুৰোধ কৰা ফাইলটো এতিয়া ইণ্ডেক্সত নাই।",
        # Discovery & Popular Movies & Movie Card
        "discovery_latest_indexed": "🆕 শেহতীয়া ইণ্ডেক্স চিনেমা",
        "discovery_movies_fallback": "চিনেমা",
        "discovery_page_header": "<b>{heading}</b> · পৃষ্ঠা {page}",
        "discovery_page_of_header": "<b>{heading}</b> · পৃষ্ঠা {page}/{total_pages}",
        "discovery_no_movies": "এতিয়ালৈকে কোনো চিনেমা ইণ্ডেক্স হোৱা নাই। আৰম্ভ কৰিবলৈ অনুমোদিত চেনেল যোগ কৰক।",
        "discovery_no_files": "এতিয়ালৈকে কোনো ফাইল ইণ্ডেক্স হোৱা নাই।",
        "tmdb_not_configured": "TMDB অনুসন্ধান এতিয়া কনফিগাৰ কৰা হোৱা নাই। পোনপটীয়াকৈ চিনেমাৰ নাম পঠিয়াওক।",
        "tmdb_usage": "ব্যৱহাৰ: <code>/tmdb Inception</code>\nপোষ্টাৰ আৰু ফাইল চাবলৈ চিনেমাৰ নাম পঠিয়াওক।",
        "tmdb_no_matches": "<b>{query}</b>ৰ বাবে কোনো TMDB ফলাফল পোৱা নগ'ল।",
        "tmdb_results_header": "<b>🎬 TMDB ফলাফল:</b> <code>{query}</code>",
        "tmdb_invalid_id": "অবৈধ মুভি আইডি।",
        "tmdb_unavailable": "মুভিৰ তথ্য উপলব্ধ নহয়।",
        "db_movie_not_found": "ডাটাবেছত মুভি পোৱা নগ'ল।",
        "getfile_session_expired": "ছেছন শেষ হৈছে। অনুগ্ৰহ কৰি মুভিটো পুনৰ খোলক।",
        "getfile_invalid_selection": "অবৈধ মুভি বাছনি।",
        "getfile_not_available_alert": "❌ এতিয়া উপলব্ধ নহয়। এডমিনক জনাবলৈ মুভি ৰিকুৱেষ্ট কৰক টিপক।",
        "getfile_selector_header": (
            "📥 <b>ফাইল / কোৱালিটি বাছনি কৰক</b>\n"
            "চিনেমা: <b>{title}</b>\n"
            "মুঠ <b>{count}</b>টা ফাইল পোৱা গ'ল · পৃষ্ঠা {page}/{total_pages}"
        ),
        "getfile_selector_expired": "ফাইল চিলেক্টৰৰ সময় শেষ হৈছে। পুনৰ ফাইল লওক টিপক।",
        "movie_card_rating": "⭐ ৰেটিং: <b>{rating}/10</b>  |  🌐 ভাষা: <b>{lang}</b>",
        "movie_card_runtime": "⏱ দৈৰ্ঘ্য: <b>{runtime} মিনিট</b>",
        "movie_card_genres": "🎭 ধৰণ: {genres}",
        "movie_card_files": "📂 উপলব্ধ ফাইল: <b>{count}</b>",
        "movie_card_no_overview": "কোনো বিৱৰণ উপলব্ধ নহয়।",
        "movie_card_view_tmdb": "TMDB ত চাওক",
        # Movie Requests
        "movie_not_found_text": (
            "দুঃখিত, এই মুহূৰ্তত <b>{query}</b> পোৱা নগ'ল। "
            "সম্ভৱতঃ এইখন এতিয়াও আপলোড হোৱা নাই। "
            "তলত ৰিকুৱেষ্ট পঠিয়াওক, আমাৰ এডমিনে পৰীক্ষা কৰিব।"
        ),
        "req_session_expired": "ৰিকুৱেষ্ট ছেছন শেষ হৈছে। অনুগ্ৰহ কৰি চিনেমাৰ নাম পুনৰ বিচাৰক।",
        "req_duplicate_text": (
            "ℹ️ আপুনি শেহতীয়াকৈ <b>{title}</b>ৰ বাবে ইতিমধ্যে ৰিকুৱেষ্ট পঠিয়াইছে। "
            "আমাৰ এডমিনে শীঘ্ৰেই ইয়াক পৰীক্ষা কৰিব!"
        ),
        "req_duplicate_toast": "শেহতীয়াকৈ ইতিমধ্যে ৰিকুৱেষ্ট কৰা হৈছে।",
        "req_submitted_text": (
            "✅ <b>{title}</b>ৰ বাবে আপোনাৰ ৰিকুৱেষ্ট এডমিনলৈ পঠিওৱা হৈছে! "
            "আমি শীঘ্ৰেই আপলোড কৰিবলৈ চেষ্টা কৰিম।"
        ),
        "req_submitted_toast": "ৰিকুৱেষ্ট পঠিওৱা হ'ল!",
        "req_error_text": (
            "⚠️ <b>{title}</b>ৰ বাবে আপোনাৰ ৰিকুৱেষ্ট নথিভুক্ত হ'ল, কিন্তু এতিয়া আগলৈ পঠিয়াব পৰা নগ'ল। "
            "অনুগ্ৰহ কৰি কিছু সময় পাছত পুনৰ চেষ্টা কৰক।"
        ),
        "req_error_toast": "কিছু সময় পাছত পুনৰ চেষ্টা কৰক।",
        # Quota
        "quota_error_text": "⚠️ এতিয়া আপোনাৰ দৈনিক সীমা পৰীক্ষা কৰিব পৰা নগ'ল। কিছু সময় পাছত চেষ্টা কৰক।",
        "quota_exceeded_text": (
            "⛔ <b>আপোনাৰ ফ্ৰী সীমা শেষ হৈছে।</b>\n"
            "আপুনি আজিৰ সকলো <b>{limit}/{limit}</b>টা ফ্ৰী অনুৰোধ ব্যৱহাৰ কৰিলে। "
            "কাইলৈ পুনৰ চেষ্টা কৰক ({reset_note}ত ৰিছেট হ'ব), "
            "বা অধিক অনুসন্ধানৰ বাবে প্ৰিমিয়াম প্লেন লওক।"
        ),
        "quota_expired_toast": "ফ্ৰী সীমা শেষ হৈছে।",
        "try_again_shortly_toast": "কিছু সময় পাছত পুনৰ চেষ্টা কৰক।",
        # Force Sub & Access
        "force_sub_title": "<b>প্ৰয়োজনীয় চেনেলত যোগ দিয়ক</b>\n\nবট ব্যৱহাৰ কৰিবলৈ তলৰ চেনেলত যোগ দি সত্যাপন কৰক টিপক।",
        "force_sub_verified": "সত্যাপন সফল হ'ল। পুনৰ স্বাগতম!",
        "force_sub_missing": "সত্যাপনৰ আগতে অনুগ্ৰহ কৰি সকলো প্ৰয়োজনীয় চেনেলত যোগ দিয়ক।",
        "maintenance_notice": "বটটো বৰ্তমান মেইণ্টেনেন্সত আছে। অনুগ্ৰহ কৰি কিছু সময় পাছত চেষ্টা কৰক।",
        "banned_notice": "এডমিনিষ্ট্ৰেটৰে আপোনাৰ প্ৰৱেশ সীমিত কৰিছে।",
        "blocked_notice": "⛔ এডমিনিষ্ট্ৰেটৰে আপোনাৰ একাউণ্ট সীমিত কৰিছে।",
        "rate_limited": "অত্যধিক অনুৰোধ। অনুগ্ৰহ কৰি কিছু ছেকেণ্ড অপেক্ষা কৰক।",
        # Language & Settings & Account & History
        "language_selected": "ভাষা সলনি কৰি <b>{lang}</b> কৰা হৈছে।",
        "language_prompt": "আপোনাৰ পছন্দৰ ভাষা বাছনি কৰক:",
        "lang_unsupported": "অসমৰ্থিত ভাষা।",
        "settings_text": (
            "<b>ব্যৱহাৰকাৰী ছেটিংছ</b>\n\n"
            "• বৰ্তমান ভাষা: <b>{lang}</b>\n"
            "• মেনু আৰু এলাৰ্ট সলনি কৰিবলৈ তলত ভাষা বাছনি কৰক।"
        ),
        "history_empty": "আপোনাৰ অনুসন্ধান ইতিহাস খালী।",
        "history_cleared": "অনুসন্ধান ইতিহাস মচি পেলোৱা হ'ল ({count}টা তথ্য)।",
        "history_header": "<b>অনুসন্ধান ইতিহাস</b>\n",
        "history_entry": "{idx}. <code>{query}</code> · {count}টা ফলাফল",
        "account_title": "<b>মোৰ একাউণ্ট</b>\n",
        "account_name": "• নাম: <b>{name}</b>",
        "account_username": "• ইউজাৰনেম: {username}",
        "account_not_set": "ছেট কৰা নাই",
        "account_user_id": "• ইউজাৰ আইডি: <code>{user_id}</code>",
        "account_plan_tier": "• প্লেন টিয়াৰ: <b>{badge}</b>",
        "account_used_today": "• আজি ব্যৱহৃত: <b>{used} / {limit}</b>",
        "account_remaining": "• বাকী আছে: <b>{remaining}</b>",
        "account_extra_balance": "• অতিৰিক্ত টপ-আপ বেলেঞ্চ: <b>{balance}</b> চাৰ্চ",
        "account_stream_admin": "• ষ্ট্ৰীম অনলাইন: <b>অসীম (এডমিন)</b>",
        "account_stream_premium": "• ষ্ট্ৰীম অনলাইন: <b>অন্তৰ্ভুক্ত</b> ({limit}/দিনলৈ · দৈনিক সীমা ব্যৱহৃত হয়)",
        "account_stream_topup": "• ষ্ট্ৰীম অনলাইন: <b>অন্তৰ্ভুক্ত</b> (টপ-আপ বেলেঞ্চ ব্যৱহৃত হয়: {balance} বাকী)",
        "account_stream_locked": "• ষ্ট্ৰীম অনলাইন: <b>লক</b> (কেৱল প্ৰিমিয়াম / টপ-আপ)",
        "account_quota_resets": "• সীমা ৰিছেট: <b>{reset_note}</b>",
        "account_premium_expiry": "• প্ৰিমিয়াম ম্যাদ: <b>{expiry}</b>",
        "account_language": "• ভাষা: <b>{lang}</b>",
        # Advanced My Profile (Credits-Based)
        "profile_title": "<b>👤 মোৰ প্ৰফাইল</b>",
        "profile_section_user": "<b>ব্যৱহাৰকাৰীৰ বিৱৰণ</b>",
        "profile_name": "• নাম: <b>{name}</b>",
        "profile_id": "• ইউজাৰ আইডি: <code>{user_id}</code>",
        "profile_lang": "• ভাষা: <b>{lang}</b>",
        "profile_section_credits": "<b>⚡ ক্ৰেডিট স্থিতি</b>",
        "profile_credits_admin": "• ক্ৰেডিট: <b>আনলিমিটেড</b> (এডমিন)",
        "profile_credits_admin_spent": "• আজি খৰচ ক্ৰেডিট: <b>{spent}</b>",
        "profile_credits_bar": "<code>{bar}</code> <b>{used}/{limit}</b>",
        "profile_credits_summary": "⚡ বাকী: <b>{remaining}</b> | খৰচ: <b>{spent}</b>",
        "profile_credits_extra": "🎁 বোনাছ / টপ-আপ ক্ৰেডিট: <b>{extra}</b>",
        "profile_section_plan": "<b>💎 প্লেন স্থিতি</b>",
        "profile_plan_name": "• প্লেন: <b>{plan_name}</b>",
        "profile_plan_status_active": "• স্থিতি: <b>সক্ৰিয় (Active)</b> ✅",
        "profile_plan_status_trial": "• স্থিতি: <b>🎁 ফ্ৰী ট্ৰায়েল সক্ৰিয়</b>",
        "profile_plan_status_admin": "• স্থিতি: <b>এডমিন — আনলিমিটেড ক্ৰেডিট</b> 🛡",
        "profile_plan_status_free": "• স্থিতি: <b>ফ্ৰী প্লেন</b>",
        "profile_plan_status_exhausted": "• স্থিতি: <b>দৈনিক কোটা শেষ</b> ⛔",
        "profile_plan_expiry": "• ম্যাদ শেষ: <b>{expiry}</b>",
        "profile_plan_time_left": "• বাকী সময়: <b>{time_left}</b>",
        "profile_plan_reset_note": "• দৈনিক ক্ৰেডিট ৰিছেট: <b>{reset_note}</b>",
        "profile_exhausted_notice": "<i>আপোনাৰ আজিৰ ফ্ৰী দৈনিক কোটা শেষ হৈছে। অনুগ্ৰহ কৰি কাইলৈ আকৌ আহক বা অব্যাহত ৰাখিবলৈ ক্ৰেডিট কিনক/প্লেন আপগ্ৰেড কৰক।</i>",
        "profile_stream_unlocked": "• ষ্ট্ৰীম অনলাইন: <b>আনলক</b> 📺",
        "profile_stream_topup": "• ষ্ট্ৰীম অনলাইন: <b>আনলক</b> ({extra} বোনাছ ক্ৰেডিট)",
        "profile_stream_locked": "• ষ্ট্ৰীম অনলাইন: <b>লক</b> (প্ৰিমিয়াম / টপ-আপ)",
        "plan_name_plan_7d": "সাপ্তাহিক প্ৰিমিয়াম",
        "plan_name_plan_30d": "মাহিলি প্ৰিমিয়াম",
        "plan_name_plan_90d": "তিনিমহীয়া প্ৰিমিয়াম",
        "plan_name_plan_180d": "ছমহীয়া প্ৰিমিয়াম",
        "plan_name_plan_365d": "বছৰেকীয়া প্ৰিমিয়াম",
        "plan_name_free_trial": "ফ্ৰী ট্ৰায়েল",
        "plan_name_free": "ফ্ৰী প্লেন",
        "plan_name_admin": "এডমিন — আনলিমিটেড",
        # Help
        "help_text": (
            "<b>সহায় আৰু কমাণ্ড</b>\n\n"
            "<b>মূল (Core)</b>\n"
            "/start — মুখ্য মেনু\n"
            "/help — সহায় আৰু কমাণ্ড তালিকা\n"
            "/about — বট আৰু অপাৰেটৰ তথ্য\n"
            "/developer — নিৰ্মাতা প্ৰফাইল আৰু লাইচেন্স\n\n"
            "<b>অনুসন্ধান আৰু ডিছকভাৰী</b>\n"
            "/search &lt;নাম&gt; — চিনেমা বিচাৰক\n"
            "/top — টপ চাৰ্চ হাব\n"
            "/trending — ট্ৰেণ্ডিং চিনেমা\n"
            "/latest — নতুন ৰিলিজ\n"
            "/tmdb &lt;নাম&gt; — TMDB চিনেমা তথ্য\n\n"
            "<b>একাউণ্ট আৰু প্লেন</b>\n"
            "/account — প্ৰফাইল আৰু দৈনিক সীমা\n"
            "/history — অনুসন্ধান ইতিহাস\n"
            "/language — ভাষা সলনি কৰক\n"
            "/settings — ব্যক্তিগত ছেটিংছ\n"
            "/plans — প্ৰিমিয়াম প্লেন আৰু টপ-আপ\n"
            "/myplan — আপোনাৰ প্লেন চাওক\n\n"
            "<b>ফ্ৰী ক্ৰেডিটছ আৰু ৰিৱাৰ্ড</b>\n"
            "/freecredits — ফ্ৰী ক্ৰেডিটছ হাব\n"
            "/invite — ইনভাইট কৰি চাৰ্চ উপাৰ্জন কৰক\n"
            "/referral — ৰেফাৰেল লিংক আৰু পৰিসংখ্যা\n"
            "/claim — দৈনিক বনাছ চেক-ইন\n"
            "/redeem &lt;কোড&gt; — প্ৰ'মো কোড ৰিডিম কৰক\n\n"
            "<b>ফৰ্ম বাতিল</b>\n"
            "/cancel — চলিত পেমেণ্ট/ৰিডিম ফৰ্ম বাতিল কৰক\n\n"
            "টিপ: চেটত চিনেমাৰ নামৰ লগত <code>1080p</code>, <code>hindi</code> বা <code>2024</code> ফিল্টাৰ দি পঠিয়াওক।"
        ),
        "help_admin_text": (
            "\n\n<b>এডমিন কমাণ্ড</b>\n"
            "• পেনেল আৰু ডেটা: /admin, /stats, /exportfiles, /deleteall, /logs\n"
            "• ইনডেক্সিং আৰু চেনেল: /index, /reindex, /channels, /addchannel, /removechannel, /setforce, /setupdate\n"
            "• ইউজাৰ আৰু প্ৰিমিয়াম: /users, /userinfo, /block, /ban, /unblock, /unban, /deleteuser, /addpremium, /removepremium\n"
            "• ছেটিংছ আৰু গ্ৰ'থ: /maintenance, /setowner, /setwelcome, /setabout, /setprice, /setlimit, /broadcast, /genpromo"
        ),
        "help_owner_text": (
            "\n\n<b>কেৱল অ'নাৰ কমাণ্ড</b>\n"
            "/addadmin · /removeadmin · /backup · /restore · /resetdb"
        ),
        # Free Credits, Invite & Earn, Daily Bonus, Redeem, Info & Rules
        "free_credits_hub_text": (
            "🎁 <b>ফ্ৰী ক্ৰেডিটছ হাব</b>\n\n"
            "অতিৰিক্ত চাৰ্চ আৰু বনাছ বেলেঞ্চ উপাৰ্জন কৰক — <b>অনুসন্ধান</b> আৰু <b>ষ্ট্ৰীম অনলাইন</b> দুয়োটাতে ব্যৱহাৰযোগ্য:\n"
            "• <b>ইনভাইট:</b> বন্ধুৰ প্ৰথম অনুসন্ধানত +{ref_reward} চাৰ্চ\n"
            "• <b>বনাছ:</b> {streak_days}-দিনৰ চেক-ইন ষ্ট্ৰীক = +{streak_reward} বনাছ চাৰ্চ\n"
            "• <b>ৰিডিম:</b> চাৰ্চ বা প্ৰিমিয়াম দিনৰ বাবে প্ৰ'মো কোড ব্যৱহাৰ কৰক\n\n"
            "তলত এটা বিকল্প বাছনি কৰক:"
        ),
        "free_credits_info_text": (
            "ℹ️ <b>ফ্ৰী ক্ৰেডিটছ — তথ্য আৰু নিয়ম</b>\n\n"
            "<b>1. 🎁 ইনভাইট আৰু উপাৰ্জন</b>\n"
            "আপোনাৰ ইউনিক লিংক শ্বেয়াৰ কৰক (<code>/invite</code>)। নতুন ব্যৱহাৰকাৰীয়ে যোগ দি প্ৰথম অনুসন্ধান শেষ কৰিলে "
            "আপুনি পাব <b>+{ref_reward} অতিৰিক্ত টপ-আপ চাৰ্চ</b>। ছেল্ফ-ৰেফাৰেল আৰু ডুপ্লিকেট ব্লক থাকে।\n\n"
            "<b>2. 📅 দৈনিক বনাছ (7-দিন ষ্ট্ৰীক)</b>\n"
            "প্ৰতি IST দিনত এবাৰ ক্লেইম কৰক (<code>/claim</code>)। একেৰাহে <b>{streak_days} দিন</b> চেক-ইন কৰিলে "
            "<b>+{streak_reward} বনাছ টপ-আপ চাৰ্চ</b> আনলক হ'ব। এদিন বাদ পৰিলে ষ্ট্ৰীক দিন 1 ৰ পৰা আৰম্ভ হ'ব।\n\n"
            "<b>3. 🎟 প্ৰ'মো / ৰিডিম কোড</b>\n"
            "<code>/redeem CODE</code> ব্যৱহাৰ কৰক বা <b>ৰিডিম</b> টিপক। ম্যাদ আৰু সৰ্বোচ্চ ব্যৱহাৰৰ সীমা প্ৰযোজ্য, "
            "আৰু প্ৰতিজন ব্যৱহাৰকাৰীয়ে এটা কোড <b>এবাৰেই</b> ৰিডিম কৰিব পাৰিব।\n\n"
            "<b>4. 💎 ফ্ৰী বনাম প্ৰিমিয়াম / টপ-আপ</b>\n"
            "• <b>ফ্ৰী:</b> {free_limit} চাৰ্চ/দিন · ষ্ট্ৰীম অনলাইন নাই · {free_del} মিনিটত ফাইল ডিলিট\n"
            "• <b>প্ৰিমিয়াম:</b> 15–100/দিন · ষ্ট্ৰীম অনলাইন (1 ষ্ট্ৰীম = 1 কোটা) · {prem_del} মিনিটত ফাইল ডিলিট\n"
            "• <b>টপ-আপ:</b> মাজৰাতি ম্যাদ শেষ নহয় · ষ্ট্ৰীম অনলাইন আনলক (1 ষ্ট্ৰীম = 1 বেলেঞ্চ)"
        ),
        "referral_share_text": "এই দ্ৰুত মুভি বটটো চাওক! HD চিনেমা বিচাৰক আৰু ষ্ট্ৰীম কৰক:",
        "referral_link_unavailable": "<i>ৰেফাৰেল লিংক এতিয়া উপলব্ধ নহয় — কিছু সময় পাছত চেষ্টা কৰক।</i>",
        "referral_screen_text": (
            "🎁 <b>ইনভাইট কৰক আৰু ফ্ৰী টপ-আপ চাৰ্চ উপাৰ্জন কৰক</b>\n\n"
            "আপোনাৰ ইউনিক ৰেফাৰেল লিংক বন্ধুসকলৰ লগত শ্বেয়াৰ কৰক। নতুন কোনোবাই আপোনাৰ লিংকত যোগ দি "
            "প্ৰথম অনুসন্ধান সম্পূর্ণ কৰিলে আপুনি পাব <b>+{reward} অতিৰিক্ত টপ-আপ চাৰ্চ</b> "
            "(কেতিয়াও ম্যাদ শেষ নহয় আৰু ষ্ট্ৰীম অনলাইনো আনলক কৰে!)।\n\n"
            "🔗 <b>আপোনাৰ ৰেফাৰেল লিংক (কপি কৰিবলৈ টিপক):</b>\n{link_line}\n\n"
            "• মুঠ সফল ইনভাইট: <b>{referral_count}</b>\n"
            "• মুঠ উপাৰ্জিত চাৰ্চ: <b>{referral_earned_searches}</b>\n"
            "• বৰ্তমান অতিৰিক্ত টপ-আপ বেলেঞ্চ: <b>{extra_searches}</b> চাৰ্চ\n\n"
            "<i>ছেল্ফ-ৰেফাৰেল আৰু ডুপ্লিকেট একাউণ্ট স্বয়ংক্ৰিয়ভাৱে ব্লক কৰা হয়।</i>"
        ),
        "referral_reward_dm": (
            "🎉 <b>ৰেফাৰেল পুৰস্কাৰ যোগ হৈছে!</b>\n\n"
            "আপুনি ইনভাইট কৰা বন্ধুৱে প্ৰথম অনুসন্ধান সম্পূৰ্ণ কৰিলে!\n"
            "• যোগ হৈছে: <b>+{reward} অতিৰিক্ত টপ-আপ চাৰ্চ</b>\n"
            "• মুঠ ইনভাইট: <b>{count}</b>\n"
            "• অতিৰিক্ত টপ-আপ বেলেঞ্চ: <b>{balance}</b> চাৰ্চ"
        ),
        "claim_already_text": (
            "📅 <b>দৈনিক বনাছ — আজি আগতেই ক্লেইম কৰিছে</b>\n\n"
            "• বৰ্তমান ষ্ট্ৰীক: <b>দিন {display_streak} / {target}</b>\n"
            "• অতিৰিক্ত টপ-আপ বেলেঞ্চ: <b>{balance}</b> চাৰ্চ\n\n"
            "ষ্ট্ৰীক অব্যাহত ৰাখিবলৈ কাইলৈ <b>12:00 AM IST</b>ৰ পাছত আকৌ আহক!"
        ),
        "claim_completed_text": (
            "🎉 <b>{target}-দিনৰ ষ্ট্ৰীক সম্পূৰ্ণ হ'ল!</b>\n\n"
            "অসাধাৰণ! আপুনি একেৰাহে <b>{target} দিন</b> চেক-ইন কৰি "
            "<b>+{reward} বনাছ টপ-আপ চাৰ্চ</b> উপাৰ্জন কৰিলে (ষ্ট্ৰীম অনলাইনতো ব্যৱহাৰযোগ্য!)।\n\n"
            "• অতিৰিক্ত টপ-আপ বেলেঞ্চ: <b>{balance}</b> চাৰ্চ\n"
            "• পৰৱৰ্তী চক্ৰ: কাইলৈ <b>দিন 1</b>ৰ পৰা নতুন আৰম্ভ হ'ব!"
        ),
        "claim_day_text": (
            "✅ <b>দৈনিক চেক-ইন ক্লেইম হ'ল — দিন {display_streak} / {target}</b>\n\n"
            "প্ৰতিদিনে ঘূৰি আহক! আপোনাৰ <b>বনাছ টপ-আপ চাৰ্চ</b> পুৰস্কাৰ পাবলৈ আৰু "
            "<b>{remaining} দিন</b> চেক-ইন কৰক।\n\n"
            "• অতিৰিক্ত টপ-আপ বেলেঞ্চ: <b>{balance}</b> চাৰ্চ\n"
            "<i>এদিন বাদ পৰিলে ষ্ট্ৰীক দিন 1ত ৰিছেট হৈ যাব।</i>"
        ),
        "claim_toast_bonus": "বনাছ আনলক হ'ল!",
        "claim_toast_already": "আজি আগতেই ক্লেইম কৰিছে।",
        "claim_toast_day": "দিন {day} ক্লেইম হ'ল!",
        "redeem_prompt_text": (
            "🎟 <b>প্ৰ'মো কোড ৰিডিম কৰক</b>\n\n"
            "এতিয়াই আপোনাৰ প্ৰ'মো কোড পঠিয়াওক (যেনে: <code>DIWALI10</code>), বা "
            "<code>/redeem CODE</code> লিখক।\nবাতিল কৰিবলৈ /cancel পঠিয়াওক।"
        ),
        "redeem_cancelled": "প্ৰ'মো কোড ৰিডিম বাতিল কৰা হৈছে।",
        "redeem_invalid_input": "অনুগ্ৰহ কৰি সঠিক প্ৰ'মো কোড পঠিয়াওক বা /cancel লিখক।",
        "redeem_ok_premium": (
            "🎉 <b>প্ৰ'মো কোড ৰিডিম হ'ল: <code>{code}</code></b>\n\n"
            "• পুৰস্কাৰ: <b>+{rval} দিনৰ প্ৰিমিয়াম</b>\n"
            "• প্ৰিমিয়াম ম্যাদ: <b>{expiry}</b>\n"
            "উচ্চ দৈনিক সীমা, ষ্ট্ৰীম অনলাইন আৰু 220-মিনিট ফাইল ৰিটেনশ্যন উপভোগ কৰক!"
        ),
        "redeem_ok_searches": (
            "🎉 <b>প্ৰ'মো কোড ৰিডিম হ'ল: <code>{code}</code></b>\n\n"
            "• পুৰস্কাৰ: <b>+{rval} অতিৰিক্ত টপ-আপ চাৰ্চ</b>\n"
            "• অতিৰিক্ত টপ-আপ বেলেঞ্চ: <b>{bal}</b> চাৰ্চ\n"
            "এইবোৰ মাজৰাতি IST ম্যাদোত্তীৰ্ণ নহয় আৰু ষ্ট্ৰীম অনলাইনতো কাম কৰে!"
        ),
        "redeem_err_invalid": "❌ অবৈধ প্ৰ'মো কোড। বানান পৰীক্ষা কৰি পুনৰ চেষ্টা কৰক।",
        "redeem_err_expired": "⏳ এই প্ৰ'মো কোডৰ ম্যাদ শেষ হৈ গৈছে।",
        "redeem_err_already": "ℹ️ আপুনি এই প্ৰ'মো কোডটো ইতিমধ্যে এবাৰ ৰিডিম কৰিছে।",
        "redeem_err_max_uses": "⚠️ এই প্ৰ'মো কোডৰ সৰ্বোচ্চ ব্যৱহাৰৰ সীমা পূৰ্ণ হৈছে।",
        "redeem_err_unavailable": "❌ এই প্ৰ'মো কোডটো বৰ্তমান উপলব্ধ নহয়।",
        # Payments, Premium Plans & Top-Up
        "payment_submitted": "পেমেণ্ট অনুৰোধ <b>{payment_id}</b> এডমিন সত্যাপনৰ বাবে পঠিওৱা হৈছে। নিশ্চিত হ'লেই আপোনাক জনোৱা হ'ব।",
        "payment_pending_note": "পেমেণ্ট কেৱল এডমিনে মেনুৱেলী সত্যাপন কৰে।",
        "plans_header_text": (
            "<b>💎 প্ৰিমিয়াম ছাবস্ক্ৰিপশ্যন প্লেন (INR ₹)</b>\n\n"
            "অধিক দৈনিক সীমা, দ্ৰুত ডাইৰেক্ট ডেলিভাৰী, অগ্ৰাধিকাৰ মুভি ৰিকুৱেষ্ট আৰু <b>ষ্ট্ৰীম অনলাইন</b>ৰ বাবে আপগ্ৰেড কৰক।\n\n"
            "<i>📺 দ্ৰষ্টব্য: ষ্ট্ৰীম অনলাইন কেৱল পেইড সদস্যসকলৰ বাবে (ফ্ৰী ব্যৱহাৰকাৰীৰ বাবে নহয়) আৰু দৈনিক সীমাৰ পৰা কটা হয় (1 ষ্ট্ৰীম = 1 কোটা)।</i>\n\n"
            "<i>⏳ পঠিওৱা ফাইল চেটত <b>{prem_del} মিনিট</b> থাকে (ফ্ৰী: {free_del} মিনিট)।</i>\n"
        ),
        "topup_header_text": (
            "<b>⚡ চাৰ্চ টপ-আপ ৱালেট</b>\n\n"
            "• অতিৰিক্ত টপ-আপ বেলেঞ্চ: <b>{balance}</b> চাৰ্চ\n\n"
            "অতিৰিক্ত চাৰ্চ মাজৰাতি IST ৰিছেট নহয়, দৈনিক সীমাৰ পাছত ব্যৱহৃত হয় আৰু <b>ষ্ট্ৰীম অনলাইন</b> আনলক কৰে (1 ষ্ট্ৰীম = 1 বেলেঞ্চ)।\n"
        ),
        "upi_id_label": "📲 UPI আইডি: <code>{upi_id}</code>",
        "upi_id_copy_label": "📲 <b>UPI আইডি (কপি কৰিবলৈ টিপক):</b> <code>{upi_id}</code>",
        "payment_after_pay_note": (
            "\nপেমেণ্ট কৰাৰ পাছত <b>✅ পেমেণ্ট হ'ল — প্ৰমাণ পঠিয়াওক</b> টিপক বা পোনপটীয়াকৈ আপোনাৰ "
            "<b>UTR / ট্ৰানজেকশ্যন ৰেফাৰেন্স আইডি</b> পঠিয়াওক (স্ক্ৰীণশ্বট ঐচ্ছিক)।\n"
            "বাতিল কৰিবলৈ /cancel পঠিয়াওক।"
        ),
        "payment_caption_body": (
            "💎 <b>{name}</b>\n"
            "• ম্যাদ: <b>{days} দিন</b>\n"
            "• সঠিক পৰিমাণ: <b>{amount}</b> ({per_day})\n\n"
            "<b>সুবিধাসমূহ:</b>\n"
            "• {limit} চাৰ্চ/দিন\n"
            "• 📺 ষ্ট্ৰীম অনলাইন: {limit}/দিনলৈ (দৈনিক সীমা ব্যৱহৃত হয় — 1 ষ্ট্ৰীম = 1 কোটা)"
        ),
        "topup_caption_body": (
            "⚡ <b>চাৰ্চ টপ-আপ — {label}</b>\n"
            "• প্ৰাপ্ত চাৰ্চ: <b>{total} চাৰ্চ</b>{bonus_line}\n"
            "• ষ্ট্ৰীম অনলাইন: <b>অন্তৰ্ভুক্ত</b> (প্ৰতি ষ্ট্ৰীমত 1 অতিৰিক্ত বেলেঞ্চ কটা হয়)\n"
            "• সঠিক পৰিমাণ: <b>{amount}</b>\n"
            "• ম্যাদ: <b>কেতিয়াও শেষ নহয়</b> (দৈনিক সীমাৰ পাছত ব্যৱহৃত হয়)"
        ),
        "topup_bonus_suffix": " (+{bonus} ফ্ৰী বনাছ)",
        "topup_pack_unavailable": "টপ-আপ পেক উপলব্ধ নহয়।",
        "topup_pack_not_found": "টপ-আপ পেক পোৱা নগ'ল। পুনৰ পেক বাছনি কৰক।",
        "plan_unavailable": "প্লেন উপলব্ধ নহয়।",
        "plan_not_found": "প্লেন পোৱা নগ'ল। পুনৰ প্লেন বাছনি কৰক।",
        "payproof_topup_prompt": (
            "📤 <b>পেমেণ্ট প্ৰমাণ জমা দিয়ক — {label}</b>\n\n"
            "সঠিক পৰিমাণ: <b>{amount}</b>\n"
            "প্ৰাপ্ত চাৰ্চ: <b>{total} চাৰ্চ</b>\n"
            "আপোনাৰ <b>12-অংকৰ UTR / ট্ৰানজেকশ্যন ৰেফাৰেন্স আইডি</b> পঠিয়াওক বা কেপশ্যনত UTR লিখি স্ক্ৰীণশ্বট আপলোড কৰক।\n"
            "বাতিল কৰিবলৈ /cancel পঠিয়াওক।"
        ),
        "payproof_plan_prompt": (
            "📤 <b>পেমেণ্ট প্ৰমাণ জমা দিয়ক — {name}</b>\n\n"
            "সঠিক পৰিমাণ: <b>{amount}</b>\n"
            "আপোনাৰ <b>12-অংকৰ UTR / ট্ৰানজেকশ্যন ৰেফাৰেন্স আইডি</b> পঠিয়াওক বা কেপশ্যনত UTR লিখি স্ক্ৰীণশ্বট আপলোড কৰক।\n"
            "বাতিল কৰিবলৈ /cancel পঠিয়াওক।"
        ),
        "payment_cancelled": "পেমেণ্ট অনুৰোধ বাতিল কৰা হৈছে।",
        "payment_invalid_input": "অবৈধ ইনপুট: {error}\nপুনৰ চেষ্টা কৰক বা /cancel পঠিয়াওক।",
        "voice_guide_premium_caption": "🎧 <b>প্ৰিমিয়াম প্লেন ভইচ গাইড</b> — শুনক কেনেকৈ পাব ষ্ট্ৰীম অনলাইন আৰু দৈনিক সীমা!",
        "voice_guide_topup_caption": "🎧 <b>টপ-আপ ৱালেট ভইচ গাইড</b> — অতিৰিক্ত চাৰ্চ কেতিয়াও শেষ নহয়, ষ্ট্ৰীম অনলাইনসহ!",
        "voice_guide_free_credits_caption": "🎧 <b>ফ্ৰী ক্ৰেডিটছ ভইচ গাইড</b> — শুনক কেনেকৈ ফ্ৰী চাৰ্চ আৰু বনাছ উপাৰ্জন কৰিব!",
        # Stream Online
        "stream_locked_exhausted": (
            "📺 <b>ষ্ট্ৰীম অনলাইন সীমা শেষ</b>\n\n"
            "আপুনি আজিৰ সকলো উপলব্ধ সীমা/বেলেঞ্চ ব্যৱহাৰ কৰি পেলাইছে।\n"
            "প্ৰতিটো ষ্ট্ৰীম <b>1 কোটা ব্যৱহাৰ</b> হিচাপে ধৰা হয় (প্ৰিমিয়াম প্লেনত 12:00 AM IST ৰিছেট)।\n\n"
            "ষ্ট্ৰীমিং অব্যাহত ৰাখিবলৈ ডাঙৰ প্ৰিমিয়াম প্লেন লওক বা চাৰ্চ টপ-আপ যোগ কৰক:"
        ),
        "stream_locked_text": (
            "📺 <b>ষ্ট্ৰীম অনলাইন (কেৱল প্ৰিমিয়াম / টপ-আপ)</b>\n\n"
            "দ্ৰুত Go MTProto প্লেয়াৰত অনলাইন ষ্ট্ৰীমিং চলে (<b>4GB</b> লৈকে ফাইল, "
            "পাছৱৰ্ড নালাগে, PlayIt আৰু VLC ছাপ'ৰ্ট)।\n\n"
            "• <b>ফ্ৰী ব্যৱহাৰকাৰীৰ বাবে উপলব্ধ নহয়।</b>\n"
            "• 💎 <b>প্ৰিমিয়াম প্লেন</b>ত অন্তৰ্ভুক্ত (দৈনিক সীমা ব্যৱহাৰ — 1 ষ্ট্ৰীম = 1 কোটা)।\n"
            "• ⚡ <b>চাৰ্চ টপ-আপ</b> পেকত অন্তৰ্ভুক্ত (প্ৰতি ষ্ট্ৰীমত 1 অতিৰিক্ত বেলেঞ্চ ব্যৱহাৰ)।\n\n"
            "লগে লগে আপগ্ৰেড আৰু ষ্ট্ৰীম কৰিবলৈ তলত টিপক:"
        ),
        "stream_ready_text": (
            "📺 <b>অনলাইন ষ্ট্ৰীমৰ বাবে সাজু</b>\n\n"
            "শিৰোনাম: <b>{title}</b>\n"
            "ফাইল: <code>{file_name}</code>\n"
            "আকাৰ: <b>{size_label}</b>\n"
            "{balance_line}\n"
            "হাই-স্পীড প্লেয়াৰ খুলিবলৈ তলত টিপক (4GB লৈকে, পাছৱৰ্ড অবিহনে):"
        ),
        "stream_quota_daily": "দৈনিক সীমা বাকী: <b>{remaining} / {daily_limit}</b> (1 কোটা ব্যৱহৃত)\n",
        "stream_quota_extra": "অতিৰিক্ত টপ-আপ বেলেঞ্চ: <b>{extra_searches}</b> চাৰ্চ বাকী (1 বেলেঞ্চ ব্যৱহৃত)\n",
        "stream_quota_unlimited": "বাকী সীমা: <b>অসীম</b>\n",
        "stream_required_toast": "ষ্ট্ৰীম অনলাইনৰ বাবে প্ৰিমিয়াম প্লেন বা চাৰ্চ টপ-আপ প্ৰয়োজন।",
        "stream_file_not_found": "ফাইল পোৱা নগ'ল। অনুগ্ৰহ কৰি পুনৰ অনুৰোধ কৰক।",
        "stream_not_configured": "ষ্ট্ৰীম ছাৰ্ভাৰ এতিয়া কনফিগাৰ কৰা হোৱা নাই। এডমিনৰ লগত যোগাযোগ কৰক।",
        "stream_quota_error": "এতিয়া আপোনাৰ সীমা পৰীক্ষা কৰিব পৰা নগ'ল। পুনৰ চেষ্টা কৰক।",
        "stream_quota_exhausted_toast": "ষ্ট্ৰীম অনলাইনৰ সীমা শেষ হৈছে।",
        "stream_ready_toast": "ষ্ট্ৰীম লিংক সাজু!",
        # Errors / Auth
        "unauthorized": "এই কাম কৰাৰ অনুমতি আপোনাৰ নাই।",
        "error_generic": "এটা সমস্যা হৈছে। অনুগ্ৰহ কৰি পুনৰ চেষ্টা কৰক।",
    },
}

# ---------------------------------------------------------------------------
# End of file — Original Creator & Author : Raj Dev (@raj_dev_01)
# [ATTRIBUTION NOTICE] : See LICENSE for attribution and redistribution terms.
# ---------------------------------------------------------------------------
