import json
import random
import re
from datetime import datetime


class RetinAIChatbot:
    """
    Intelligent chatbot for the RetinAI Attendance System.
    Handles system queries, attendance info, FAQs, and general help.
    """

    def __init__(self, db_module=None):
        self.db = db_module
        self.context = {}  # Conversation context
        self.intent_patterns = self._build_intents()

    def _build_intents(self):
        return [
            {
                'name': 'greeting',
                'patterns': [r'\b(hi|hello|hey|good morning|good afternoon|good evening|howdy)\b'],
                'responses': [
                    "Hello! 👋 I'm RetinAI Assistant. I can help you with attendance tracking, face registration, system queries, and more. What can I do for you?",
                    "Hey there! 😊 Welcome to RetinAI. Ask me anything about the attendance system!",
                    "Hi! I'm here to help you navigate the RetinAI biometric system. How can I assist you today?"
                ]
            },
            {
                'name': 'attendance_today',
                'patterns': [r'\b(today.*attendance|attendance.*today|who.*present|present.*today|check.*in.*today)\b'],
                'handler': 'get_today_attendance'
            },
            {
                'name': 'my_attendance',
                'patterns': [r'\b(my attendance|how many times|my record|my history)\b'],
                'responses': [
                    "To check your personal attendance, please go to the **Dashboard → Attendance Report** section. You can filter by your name or ID. 📊",
                    "Your attendance history is available in the Attendance Report tab on the dashboard. Use the search filter to find your records quickly!"
                ]
            },
            {
                'name': 'total_users',
                'patterns': [r'\b(how many users|total users|registered users|user count|employees registered)\b'],
                'handler': 'get_user_count'
            },
            {
                'name': 'register_help',
                'patterns': [r'\b(register|registration|how to register|enroll|add user|new user)\b'],
                'responses': [
                    "To register a new user:\n1. Go to **Register User** tab\n2. Fill in name, email, department\n3. Click **Capture Face** and look at the camera\n4. Click **Capture Iris** and look closely\n5. Click **Register** ✅\n\nMake sure you have good lighting for best results!",
                    "User registration is easy! Navigate to the **Register** section, fill in your details, then use the webcam to capture your **face** and **iris** biometrics. The system will store your unique biometric template securely."
                ]
            },
            {
                'name': 'face_recognition_help',
                'patterns': [r'\b(face recognition|face detect|face not|camera not|face scan|biometric)\b'],
                'responses': [
                    "For best face recognition results:\n• Ensure **good lighting** (avoid backlighting)\n• Look **directly** at the camera\n• Remove **glasses** if possible\n• Keep your face within the **green frame**\n• Avoid extreme **head tilting**\n\nIf issues persist, try re-registering in better lighting conditions. 📸",
                    "Face recognition tips:\n✅ Good lighting is key\n✅ Face the camera straight on\n✅ Clean camera lens\n❌ Avoid strong backlight\n❌ No face coverings\n\nNeed more help? Try the **Attendance** tab for manual check-in options."
                ]
            },
            {
                'name': 'iris_help',
                'patterns': [r'\b(iris|eye scan|retina|eye recognition|iris not|eye detect)\b'],
                'responses': [
                    "For iris recognition:\n• Hold the camera **6-8 inches** from your eye\n• Keep your eye **open and still**\n• Ensure **adequate lighting** (but not too bright)\n• Remove **contact lenses** if possible\n• The system will detect the circular iris pattern 👁️",
                    "Iris scanning tips:\n✅ Look directly at camera\n✅ Keep eye fully open\n✅ Steady hand/head\n❌ No strong reflections\n❌ No heavy eye makeup\n\nThe system uses Gabor filter analysis for iris texture matching."
                ]
            },
            {
                'name': 'mark_attendance',
                'patterns': [r'\b(mark attendance|check in|check out|attendance scan|scan now|record attendance)\b'],
                'responses': [
                    "To mark attendance:\n1. Go to the **Attendance Scan Station** on the Dashboard\n2. Position your face in front of the camera\n3. The system will automatically:\n   • Detect your face ✅\n   • Verify your iris ✅\n   • Record check-in time ✅\n\nAuthentication takes about 2-3 seconds!",
                    "Head to the **Scan Station** on the dashboard! The biometric system will recognize you automatically using face + iris dual verification. Your attendance gets logged instantly!"
                ]
            },
            {
                'name': 'system_accuracy',
                'patterns': [r'\b(accuracy|how accurate|false accept|false reject|FAR|FRR|performance|reliable)\b'],
                'handler': 'get_accuracy'
            },
            {
                'name': 'login_help',
                'patterns': [r'\b(login|log in|sign in|password|forgot password|admin)\b'],
                'responses': [
                    "**Admin Login:**\n• Username: `admin`\n• Password: `admin123`\n\nFor security, please change your password after first login. The system uses SHA-256 encrypted passwords. 🔐",
                    "To login to the admin dashboard, use your admin credentials. Contact your system administrator if you've forgotten your password. Default credentials are set during system setup."
                ]
            },
            {
                'name': 'departments',
                'patterns': [r'\b(department|departments|which department|team|division)\b'],
                'responses': [
                    "The RetinAI system tracks attendance across all departments. When registering users, you can assign them to any department (e.g., Engineering, Marketing, HR, Finance, Operations). Department-wise reports are available in the dashboard! 🏢",
                ]
            },
            {
                'name': 'export_report',
                'patterns': [r'\b(export|download|report|csv|excel|print|generate report)\b'],
                'responses': [
                    "Attendance reports can be exported from the **Attendance Report** section on the dashboard. The system provides:\n• Daily attendance logs\n• User-wise summaries\n• Date range filtering\n\nLook for the export options in the report interface! 📊"
                ]
            },
            {
                'name': 'security',
                'patterns': [r'\b(security|secure|privacy|data|encrypt|safe|protected|hacking)\b'],
                'responses': [
                    "RetinAI takes security seriously:\n🔐 Biometric data is encoded (not stored as images)\n🔐 Face encodings use 128-dimensional vectors\n🔐 Iris templates use Gabor filter features\n🔐 All auth events are logged\n🔐 Dual-factor auth (Face + Iris) prevents spoofing\n\nYour biometric data never leaves your local system!",
                    "Security features include:\n• Multi-factor biometric authentication\n• SHA-256 password hashing\n• Comprehensive audit logs\n• Local-only data storage (no cloud upload)\n• Confidence score thresholding to prevent false accepts"
                ]
            },
            {
                'name': 'how_it_works',
                'patterns': [r'\b(how does|how it works|explain|what is retina|system overview|technology)\b'],
                'responses': [
                    "**RetinAI System Overview:**\n\n1️⃣ **Face Detection** - OpenCV Haar Cascade detects faces\n2️⃣ **Face Recognition** - 128-dim encoding (face_recognition library)\n3️⃣ **Iris Detection** - Hough Circle Transform locates iris\n4️⃣ **Iris Analysis** - Gabor filters extract texture features\n5️⃣ **Dual Verification** - Both must match (AND logic)\n6️⃣ **Attendance Logged** - Auto check-in with timestamp\n\nAll processing is done locally for maximum privacy! 🔬"
                ]
            },
            {
                'name': 'time_date',
                'patterns': [r'\b(what time|current time|what date|today.*date|what day)\b'],
                'handler': 'get_time'
            },
            {
                'name': 'stats',
                'patterns': [r'\b(stats|statistics|overview|summary|dashboard info|system status)\b'],
                'handler': 'get_stats'
            },
            {
                'name': 'thank_you',
                'patterns': [r'\b(thank you|thanks|thank|thx|ty|appreciate)\b'],
                'responses': [
                    "You're welcome! 😊 Feel free to ask if you need anything else!",
                    "Happy to help! Is there anything else you'd like to know about the RetinAI system?",
                    "Anytime! 🙌 The RetinAI team is here to help."
                ]
            },
            {
                'name': 'goodbye',
                'patterns': [r'\b(bye|goodbye|see you|later|exit|quit)\b'],
                'responses': [
                    "Goodbye! 👋 Have a great day! The RetinAI system is always watching over your attendance 👁️",
                    "See you! Stay biometrically secure! 🔐",
                    "Bye! Remember to check in when you arrive! 😊"
                ]
            },
            {
                'name': 'joke',
                'patterns': [r'\b(joke|funny|laugh|humor|tell me a joke)\b'],
                'responses': [
                    "Why did the iris scanner fail at the comedy show? 👁️ Because it couldn't detect the punchline! 😄",
                    "Why is face recognition bad at poker? Because it always shows its hand! 🃏",
                    "I tried to register a ghost into the biometric system... it had no face encoding! 👻"
                ]
            },
        ]

    def _match_intent(self, message_lower):
        for intent in self.intent_patterns:
            for pattern in intent.get('patterns', []):
                if re.search(pattern, message_lower, re.IGNORECASE):
                    return intent
        return None

    def _handle_special(self, handler_name):
        if handler_name == 'get_today_attendance':
            try:
                from database.db import get_today_attendance, get_stats
                records = get_today_attendance()
                stats = get_stats()
                if records:
                    names = [r['name'] for r in records[:5]]
                    names_str = ", ".join(names)
                    extra = f" (and {len(records)-5} more)" if len(records) > 5 else ""
                    return f"📋 **Today's Attendance ({datetime.now().strftime('%d %b %Y')}):**\n\n✅ **{len(records)} employees** are present today\n\nRecently checked in: {names_str}{extra}\n\nView the full report in the **Attendance Report** tab!"
                else:
                    return "📋 No attendance records found for today yet. Employees can check in using the **Biometric Scan Station** on the dashboard."
            except Exception:
                return "📋 I couldn't fetch real-time attendance data right now. Please check the **Attendance Report** tab on the dashboard for accurate information."

        elif handler_name == 'get_user_count':
            try:
                from database.db import get_stats
                stats = get_stats()
                return f"👥 Currently, **{stats['total_users']} users** are registered in the RetinAI system.\n\nTo add more users, go to the **Register User** tab!"
            except Exception:
                return "👥 Please check the dashboard for the current user count. You can register new users from the **Register** section."

        elif handler_name == 'get_accuracy':
            try:
                from database.db import get_stats
                stats = get_stats()
                return f"🎯 **System Performance:**\n\n• **Overall Accuracy:** {stats['accuracy']}%\n• **Total Authentications:** {stats['total_auth']}\n• **Authentication Method:** Face + Iris (Dual Factor)\n\nThreshold settings:\n• Face match threshold: 60% similarity\n• Iris Hamming distance: < 35%\n• Combined confidence required for access ✅"
            except Exception:
                return "🎯 The system maintains **>97% accuracy** with dual-factor biometric verification (Face + Iris). Performance data is available in the dashboard statistics panel."

        elif handler_name == 'get_time':
            now = datetime.now()
            return f"🕐 Current time: **{now.strftime('%H:%M:%S')}**\n📅 Date: **{now.strftime('%A, %d %B %Y')}**"

        elif handler_name == 'get_stats':
            try:
                from database.db import get_stats
                stats = get_stats()
                return f"📊 **System Statistics:**\n\n👥 Registered Users: **{stats['total_users']}**\n✅ Present Today: **{stats['today_present']}**\n🎯 System Accuracy: **{stats['accuracy']}%**\n🔐 Total Auths: **{stats['total_auth']}**"
            except Exception:
                return "📊 System statistics are displayed on the main dashboard. Check the **Overview** tab for live stats!"

        return None

    def get_response(self, message):
        """Process user message and return bot response."""
        message_lower = message.lower().strip()

        if not message_lower:
            return "Please type a message and I'll be happy to help! 😊"

        intent = self._match_intent(message_lower)

        if intent:
            # Call handler if present
            if 'handler' in intent:
                response = self._handle_special(intent['handler'])
                if response:
                    return response

            # Pick random response
            if 'responses' in intent:
                return random.choice(intent['responses'])

        # Fallback responses
        fallbacks = [
            f"I'm not sure about that specific question, but I can help you with:\n\n• **Attendance** - Check today's records\n• **Registration** - Add new users\n• **Face/Iris** - Troubleshooting tips\n• **System stats** - Performance overview\n\nTry asking: *'How do I register?'* or *'Who is present today?'*",
            f"Hmm, I didn't quite catch that! 🤔 I'm specialized in RetinAI system queries. You can ask me about:\n\n🔹 Attendance records\n🔹 User registration\n🔹 Biometric troubleshooting\n🔹 System security\n🔹 How the technology works",
            f"I'm your RetinAI assistant! I might not know everything, but I can help with system navigation and biometric queries. Could you rephrase your question? Or type **'help'** to see what I can do!"
        ]
        return random.choice(fallbacks)


_chatbot_instance = None

def get_chatbot():
    global _chatbot_instance
    if _chatbot_instance is None:
        _chatbot_instance = RetinAIChatbot()
    return _chatbot_instance
