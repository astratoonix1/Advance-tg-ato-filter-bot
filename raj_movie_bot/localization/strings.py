# Creator / Credit: Raj (@raj_dev_01) — https://t.me/raj_dev_01
"""Complete translation catalogs for English, Hindi, Bengali, and Assamese."""

from __future__ import annotations

TRANSLATIONS: dict[str, dict[str, str]] = {
    "en": {
        "lang_name": "English",
        "btn_search": "🔍 Search Movies",
        "btn_trending": "🔥 Trending Movies",
        "btn_top": "⭐ Top Rated Movies",
        "btn_popular": "🎬 Popular Movies",
        "btn_latest": "🆕 Latest Movies",
        "btn_available": "📂 Available Movies",
        "btn_account": "👤 My Account",
        "btn_premium": "💎 Premium Plans",
        "btn_history": "🕘 Search History",
        "btn_language": "🌐 Language Settings",
        "btn_help": "❓ Help",
        "btn_about": "ℹ️ About",
        "btn_developer": "👨‍💻 Developer",
        "btn_developer_profile": "👤 Developer Profile",
        "btn_admin": "🛡 Admin Panel",
        "btn_back": "⬅️ Back",
        "btn_home": "🏠 Main Menu",
        "btn_prev": "◀ Prev",
        "btn_next": "Next ▶",
        "btn_verify_join": "✅ Verify Joined",
        "btn_clear_history": "🗑 Clear History",
        "btn_select_plan": "Select Plan",
        "btn_update_channel": "📢 Update Channel",
        "btn_support_group": "💬 Support Group",
        "welcome_greeting": "Welcome, <b>{name}</b>!",
        "welcome_subtitle": "Your complete authorized movie discovery, indexing, and auto-filter ecosystem.",
        "search_prompt": "Send any movie title to search (you can include year, quality, or language).\nExample: <code>Inception 2010 1080p hindi</code>",
        "search_no_results": "No indexed files matched <b>{query}</b>.",
        "search_did_you_mean": "Did you mean: <b>{suggestion}</b>?",
        "search_limit_reached": "You have reached your daily search limit ({limit}/day). Upgrade to Premium via /myplan for higher limits.",
        "search_results_header": "Results for <b>{query}</b> ({count} found · Page {page}/{total_pages})",
        "force_sub_title": "<b>Join Required Channels</b>\n\nPlease join the official channel(s) below to continue using this bot, then tap Verify.",
        "force_sub_verified": "Verification successful. Welcome back!",
        "force_sub_missing": "Please join all required channels before verifying.",
        "maintenance_notice": "The bot is currently under scheduled maintenance. Please check back shortly.",
        "banned_notice": "Your access to this bot has been restricted by an administrator.",
        "rate_limited": "Too many requests. Please wait a few seconds and try again.",
        "language_selected": "Language updated to <b>{lang}</b>.",
        "language_prompt": "Choose your preferred language:",
        "history_empty": "Your search history is empty.",
        "history_cleared": "Search history cleared ({count} entries removed).",
        "help_text": (
            "<b>Help & Commands</b>\n\n"
            "/start — Main menu & bot status\n"
            "/search &lt;title&gt; — Search indexed movies\n"
            "/trending — Trending movies (TMDB)\n"
            "/top — Top rated movies (TMDB)\n"
            "/latest — Newly indexed files\n"
            "/history — Your search history\n"
            "/account — Profile & daily quota\n"
            "/myplan — View or upgrade Premium\n"
            "/language — Switch language (EN/HI/BN/AS)\n"
            "/settings — User preferences\n"
            "/about — Bot & developer info\n"
            "/developer — Developer profile & photo (@raj_dev_01)\n\n"
            "Tip: Type a movie name directly in chat with optional filters like <code>1080p</code>, <code>hindi</code>, or <code>2024</code>."
        ),
        "payment_submitted": "Payment request <b>{payment_id}</b> submitted for manual admin review. You will be notified once verified.",
        "payment_pending_note": "Payments are verified manually by administrators and never auto-approved.",
        "file_not_found": "Requested file is no longer available in the index.",
        "unauthorized": "You are not authorized to perform this action.",
        "error_generic": "Something went wrong while processing your request. Please try again.",
    },
    "hi": {
        "lang_name": "हिन्दी",
        "btn_search": "🔍 फिल्में खोजें",
        "btn_trending": "🔥 ट्रेंडिंग फिल्में",
        "btn_top": "⭐ टॉप रेटेड फिल्में",
        "btn_popular": "🎬 लोकप्रिय फिल्में",
        "btn_latest": "🆕 नवीनतम फिल्में",
        "btn_available": "📂 उपलब्ध फिल्में",
        "btn_account": "👤 मेरा खाता",
        "btn_premium": "💎 प्रीमियम प्लान",
        "btn_history": "🕘 खोज इतिहास",
        "btn_language": "🌐 भाषा सेटिंग्स",
        "btn_help": "❓ सहायता",
        "btn_about": "ℹ️ जानकारी",
        "btn_developer": "👨‍💻 डेवलपर",
        "btn_developer_profile": "👤 डेवलपर प्रोफ़ाइल",
        "btn_admin": "🛡 एडमिन पैनल",
        "btn_back": "⬅️ पीछे",
        "btn_home": "🏠 मुख्य मेनू",
        "btn_prev": "◀ पिछला",
        "btn_next": "अगला ▶",
        "btn_verify_join": "✅ सत्यापित करें",
        "btn_clear_history": "🗑 इतिहास साफ़ करें",
        "btn_select_plan": "प्लान चुनें",
        "btn_update_channel": "📢 अपडेट चैनल",
        "btn_support_group": "💬 सपोर्ट ग्रुप",
        "welcome_greeting": "स्वागत है, <b>{name}</b>!",
        "welcome_subtitle": "आपका अधिकृत मूवी खोज, इंडेक्सिंग और ऑटो-फ़िल्टर प्लेटफ़ॉर्म।",
        "search_prompt": "किसी भी फिल्म का नाम भेजें (वर्ष, क्वालिटी या भाषा जोड़ सकते हैं)।\nउदाहरण: <code>Inception 2010 1080p hindi</code>",
        "search_no_results": "<b>{query}</b> के लिए कोई इंडेक्स फ़ाइल नहीं मिली।",
        "search_did_you_mean": "क्या आपका मतलब था: <b>{suggestion}</b>?",
        "search_limit_reached": "आपकी दैनिक खोज सीमा ({limit}/दिन) समाप्त हो गई है। अधिक सीमा के लिए /myplan से प्रीमियम लें।",
        "search_results_header": "<b>{query}</b> के परिणाम ({count} मिले · पृष्ठ {page}/{total_pages})",
        "force_sub_title": "<b>आवश्यक चैनल जॉइन करें</b>\n\nबॉट उपयोग जारी रखने के लिए नीचे दिए गए चैनल जॉइन करें और सत्यापित करें दबाएं।",
        "force_sub_verified": "सत्यापन सफल रहा। फिर से स्वागत है!",
        "force_sub_missing": "सत्यापन से पहले कृपया सभी आवश्यक चैनल जॉइन करें।",
        "maintenance_notice": "बॉट अभी रखरखाव मोड में है। कृपया थोड़ी देर बाद पुनः प्रयास करें।",
        "banned_notice": "एडमिनिस्ट्रेटर द्वारा आपका एक्सेस प्रतिबंधित कर दिया गया है।",
        "rate_limited": "बहुत अधिक अनुरोध। कृपया कुछ सेकंड प्रतीक्षा करें।",
        "language_selected": "भाषा बदलकर <b>{lang}</b> कर दी गई है।",
        "language_prompt": "अपनी पसंदीदा भाषा चुनें:",
        "history_empty": "आपका खोज इतिहास खाली है।",
        "history_cleared": "खोज इतिहास साफ़ किया गया ({count} प्रविष्टियाँ हटाई गईं)।",
        "help_text": (
            "<b>सहायता और कमांड</b>\n\n"
            "/start — मुख्य मेनू और बॉट स्थिति\n"
            "/search &lt;नाम&gt; — फिल्में खोजें\n"
            "/trending — ट्रेंडिंग फिल्में (TMDB)\n"
            "/top — टॉप रेटेड फिल्में (TMDB)\n"
            "/latest — नई इंडेक्स फ़ाइलें\n"
            "/history — खोज इतिहास\n"
            "/account — प्रोफ़ाइल और दैनिक कोटा\n"
            "/myplan — प्रीमियम प्लान देखें\n"
            "/language — भाषा बदलें (EN/HI/BN/AS)\n"
            "/settings — उपयोगकर्ता सेटिंग्स\n"
            "/about — बॉट और डेवलपर जानकारी\n"
            "/developer — डेवलपर प्रोफ़ाइल और फ़ोटो (@raj_dev_01)"
        ),
        "payment_submitted": "भुगतान अनुरोध <b>{payment_id}</b> एडमिन सत्यापन के लिए भेजा गया है।",
        "payment_pending_note": "भुगतान की पुष्टि केवल एडमिन द्वारा मैन्युअल रूप से की जाती है।",
        "file_not_found": "अनुरोधित फ़ाइल अब इंडेक्स में उपलब्ध नहीं है।",
        "unauthorized": "आपको इस कार्य की अनुमति नहीं है।",
        "error_generic": "अनुरोध संसाधित करते समय समस्या आई। कृपया पुनः प्रयास करें।",
    },
    "bn": {
        "lang_name": "বাংলা",
        "btn_search": "🔍 সিনেমা খুঁজুন",
        "btn_trending": "🔥 ট্রেন্ডিং সিনেমা",
        "btn_top": "⭐ টপ রেটেড সিনেমা",
        "btn_popular": "🎬 জনপ্রিয় সিনেমা",
        "btn_latest": "🆕 সর্বশেষ সিনেমা",
        "btn_available": "📂 উপলব্ধ সিনেমা",
        "btn_account": "👤 আমার অ্যাকাউন্ট",
        "btn_premium": "💎 প্রিমিয়াম প্ল্যান",
        "btn_history": "🕘 সার্চ ইতিহাস",
        "btn_language": "🌐 ভাষা সেটিংস",
        "btn_help": "❓ সাহায্য",
        "btn_about": "ℹ️ সম্পর্কে",
        "btn_developer": "👨‍💻 ডেভেলপার",
        "btn_developer_profile": "👤 ডেভেলপার প্রোফাইল",
        "btn_admin": "🛡 অ্যাডমিন প্যানেল",
        "btn_back": "⬅️ পিছনে",
        "btn_home": "🏠 প্রধান মেনু",
        "btn_prev": "◀ পূর্ববর্তী",
        "btn_next": "পরবর্তী ▶",
        "btn_verify_join": "✅ যাচাই করুন",
        "btn_clear_history": "🗑 ইতিহাস মুছুন",
        "btn_select_plan": "প্ল্যান নির্বাচন",
        "btn_update_channel": "📢 আপডেট চ্যানেল",
        "btn_support_group": "💬 সাপোর্ট গ্রুপ",
        "welcome_greeting": "স্বাগতম, <b>{name}</b>!",
        "welcome_subtitle": "আপনার অনুমোদিত সিনেমা অনুসন্ধান, ইনডেক্সিং ও অটো-ফিল্টার সিস্টেম।",
        "search_prompt": "যেকোনো সিনেমার নাম পাঠান (বছর, কোয়ালিটি বা ভাষা যোগ করতে পারেন)।\nউদাহরণ: <code>Inception 2010 1080p hindi</code>",
        "search_no_results": "<b>{query}</b> এর জন্য কোনো ফাইল পাওয়া যায়নি।",
        "search_did_you_mean": "আপনি কি বোঝাতে চেয়েছেন: <b>{suggestion}</b>?",
        "search_limit_reached": "আপনার দৈনিক সার্চ সীমা ({limit}/দিন) শেষ হয়েছে। /myplan থেকে প্রিমিয়াম নিন।",
        "search_results_header": "<b>{query}</b> এর ফলাফল ({count} টি · পৃষ্ঠা {page}/{total_pages})",
        "force_sub_title": "<b>প্রয়োজনীয় চ্যানেলে যোগ দিন</b>\n\nবট ব্যবহার চালিয়ে যেতে নিচের চ্যানেলে যোগ দিয়ে যাচাই করুন চাপুন।",
        "force_sub_verified": "যাচাই সফল হয়েছে। আবার স্বাগতম!",
        "force_sub_missing": "যাচাই করার আগে সব প্রয়োজনীয় চ্যানেলে যোগ দিন।",
        "maintenance_notice": "বটটি বর্তমানে রক্ষণাবেক্ষণের অধীনে রয়েছে। অনুগ্রহ করে পরে চেষ্টা করুন।",
        "banned_notice": "অ্যাডমিনিস্ট্রেটর আপনার অ্যাক্সেস সীমিত করেছেন।",
        "rate_limited": "অনেক বেশি অনুরোধ। কয়েক সেকেন্ড অপেক্ষা করে আবার চেষ্টা করুন।",
        "language_selected": "ভাষা পরিবর্তন করে <b>{lang}</b> করা হয়েছে।",
        "language_prompt": "আপনার পছন্দের ভাষা নির্বাচন করুন:",
        "history_empty": "আপনার সার্চ ইতিহাস খালি।",
        "history_cleared": "সার্চ ইতিহাস মুছে ফেলা হয়েছে ({count} টি এন্ট্রি)।",
        "help_text": (
            "<b>সাহায্য ও কমান্ড</b>\n\n"
            "/start — প্রধান মেনু ও বটের অবস্থা\n"
            "/search &lt;নাম&gt; — সিনেমা খুঁজুন\n"
            "/trending — ট্রেন্ডিং সিনেমা (TMDB)\n"
            "/top — টপ রেটেড সিনেমা (TMDB)\n"
            "/latest — সর্বশেষ ফাইল\n"
            "/history — সার্চ ইতিহাস\n"
            "/account — প্রোফাইল ও দৈনিক কোটা\n"
            "/myplan — প্রিমিয়াম প্ল্যান\n"
            "/language — ভাষা পরিবর্তন (EN/HI/BN/AS)\n"
            "/settings — সেটিংস\n"
            "/about — বট ও ডেভেলপার তথ্য\n"
            "/developer — ডেভেলপার প্রোফাইল ও ছবি (@raj_dev_01)"
        ),
        "payment_submitted": "পেমেন্ট অনুরোধ <b>{payment_id}</b> অ্যাডমিন যাচাইয়ের জন্য পাঠানো হয়েছে।",
        "payment_pending_note": "পেমেন্ট শুধুমাত্র অ্যাডমিন দ্বারা ম্যানুয়ালি যাচাই করা হয়।",
        "file_not_found": "অনুরোধকৃত ফাইলটি আর ইনডেক্সে নেই।",
        "unauthorized": "এই কাজটি করার অনুমতি আপনার নেই।",
        "error_generic": "একটি ত্রুটি ঘটেছে। অনুগ্রহ করে আবার চেষ্টা করুন।",
    },
    "as": {
        "lang_name": "অসমীয়া",
        "btn_search": "🔍 চিনেমা বিচাৰক",
        "btn_trending": "🔥 ট্ৰেণ্ডিং চিনেমা",
        "btn_top": "⭐ টপ ৰেটেড চিনেমা",
        "btn_popular": "🎬 জনপ্ৰিয় চিনেমা",
        "btn_latest": "🆕 শেহতীয়া চিনেমা",
        "btn_available": "📂 উপলব্ধ চিনেমা",
        "btn_account": "👤 মোৰ একাউণ্ট",
        "btn_premium": "💎 প্ৰিমিয়াম প্লেন",
        "btn_history": "🕘 অনুসন্ধান ইতিহাস",
        "btn_language": "🌐 ভাষা ছেটিংছ",
        "btn_help": "❓ সহায়",
        "btn_about": "ℹ️ বিষয়ে",
        "btn_developer": "👨‍💻 ডেভেলপাৰ",
        "btn_developer_profile": "👤 ডেভেলপাৰ প্ৰফাইল",
        "btn_admin": "🛡 এডমিন পেনেল",
        "btn_back": "⬅️ পিছুৱাওক",
        "btn_home": "🏠 মুখ্য মেনু",
        "btn_prev": "◀ পূৰ্বৱৰ্তী",
        "btn_next": "পৰৱৰ্তী ▶",
        "btn_verify_join": "✅ সত্যাপন কৰক",
        "btn_clear_history": "🗑 ইতিহাস মচক",
        "btn_select_plan": "প্লেন বাছনি কৰক",
        "btn_update_channel": "📢 আপডেট চেনেল",
        "btn_support_group": "💬 চাপৰ্ট গ্ৰুপ",
        "welcome_greeting": "স্বাগতম, <b>{name}</b>!",
        "welcome_subtitle": "আপোনাৰ অনুমোদিত চিনেমা অনুসন্ধান, ইণ্ডেক্সিং আৰু অটো-ফিল্টাৰ ব্যৱস্থা।",
        "search_prompt": "যিকোনো চিনেমাৰ নাম পঠিয়াওক (বছৰ, কোৱালিটি বা ভাষা যোগ কৰিব পাৰে)।\nউদাহৰণ: <code>Inception 2010 1080p hindi</code>",
        "search_no_results": "<b>{query}</b>ৰ বাবে কোনো ফাইল পোৱা নগ'ল।",
        "search_did_you_mean": "আপুনি বুজাব বিচাৰিছে নেকি: <b>{suggestion}</b>?",
        "search_limit_reached": "আপোনাৰ দৈনিক অনুসন্ধান সীমা ({limit}/দিন) শেষ হৈছে। /myplan ৰ পৰা প্ৰিমিয়াম লওক।",
        "search_results_header": "<b>{query}</b>ৰ ফলাফল ({count}টা · পৃষ্ঠা {page}/{total_pages})",
        "force_sub_title": "<b>প্ৰয়োজনীয় চেনেলত যোগ দিয়ক</b>\n\nবট ব্যৱহাৰ কৰিবলৈ তলৰ চেনেলত যোগ দি সত্যাপন কৰক টিপক।",
        "force_sub_verified": "সত্যাপন সফল হ'ল। পুনৰ স্বাগতম!",
        "force_sub_missing": "সত্যাপনৰ আগতে অনুগ্ৰহ কৰি সকলো প্ৰয়োজনীয় চেনেলত যোগ দিয়ক।",
        "maintenance_notice": "বটটো বৰ্তমান মেইণ্টেনেন্সত আছে। অনুগ্ৰহ কৰি কিছু সময় পাছত চেষ্টা কৰক।",
        "banned_notice": "এডমিনিষ্ট্ৰেটৰে আপোনাৰ প্ৰৱেশ সীমিত কৰিছে।",
        "rate_limited": "অত্যধিক অনুৰোধ। অনুগ্ৰহ কৰি কিছু ছেকেণ্ড অপেক্ষা কৰক।",
        "language_selected": "ভাষা সলনি কৰি <b>{lang}</b> কৰা হৈছে।",
        "language_prompt": "আপোনাৰ পছন্দৰ ভাষা বাছনি কৰক:",
        "history_empty": "আপোনাৰ অনুসন্ধান ইতিহাস খালী।",
        "history_cleared": "অনুসন্ধান ইতিহাস মচি পেলোৱা হ'ল ({count}টা তথ্য)।",
        "help_text": (
            "<b>সহায় আৰু কমাণ্ড</b>\n\n"
            "/start — মুখ্য মেনু আৰু বটৰ অৱস্থা\n"
            "/search &lt;নাম&gt; — চিনেমা বিচাৰক\n"
            "/trending — ট্ৰেণ্ডিং চিনেমা (TMDB)\n"
            "/top — টপ ৰেটেড চিনেমা (TMDB)\n"
            "/latest — শেহতীয়া ফাইল\n"
            "/history — অনুসন্ধান ইতিহাস\n"
            "/account — প্ৰফাইল আৰু দৈনিক সীমা\n"
            "/myplan — প্ৰিমিয়াম প্লেন\n"
            "/language — ভাষা সলনি (EN/HI/BN/AS)\n"
            "/settings — ছেটিংছ\n"
            "/about — বট আৰু ডেভেলপাৰৰ তথ্য\n"
            "/developer — ডেভেলপাৰ প্ৰফাইল আৰু ফটো (@raj_dev_01)"
        ),
        "payment_submitted": "পেমেণ্ট অনুৰোধ <b>{payment_id}</b> এডমিন সত্যাপনৰ বাবে পঠিওৱা হৈছে।",
        "payment_pending_note": "পেমেণ্ট কেৱল এডমিনে মেনুৱেলী সত্যাপন কৰে।",
        "file_not_found": "অনুৰোধ কৰা ফাইলটো এতিয়া ইণ্ডেক্সত নাই।",
        "unauthorized": "এই কাম কৰাৰ অনুমতি আপোনাৰ নাই।",
        "error_generic": "এটা সমস্যা হৈছে। অনুগ্ৰহ কৰি পুনৰ চেষ্টা কৰক।",
    },
}
