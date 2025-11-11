from decouple import config

class Config:
    # Email Configuration
    EMAIL_ADDRESS = config('EMAIL_ADDRESS', default='')
    EMAIL_PASSWORD = config('EMAIL_PASSWORD', default='')
    IMAP_SERVER = config('IMAP_SERVER', default='imap.gmail.com')
    IMAP_PORT = config('IMAP_PORT', default=993, cast=int)
    
    # Twilio Configuration
    TWILIO_ACCOUNT_SID = config('TWILIO_ACCOUNT_SID', default='')
    TWILIO_AUTH_TOKEN = config('TWILIO_AUTH_TOKEN', default='')
    TWILIO_PHONE_NUMBER = config('TWILIO_PHONE_NUMBER', default='')
    
    # Default recipient phone number (for testing)
    DEFAULT_RECIPIENT = config('DEFAULT_RECIPIENT', default='+917259202884')
    
    # Reminder Schedule Configuration (days before event)
    REMINDER_INTERVALS = [7, 3, 1, 0]  # Days before event to send reminders
    
    # Scheduler Configuration
    CHECK_EMAIL_INTERVAL = config('CHECK_EMAIL_INTERVAL', default=60, cast=int)  # minutes
    
    # Email Search Keywords
    EMAIL_KEYWORDS = ['meeting', 'event', 'appointment', 'conference', 'discussion']
    
    # Logging
    LOG_FILE = 'meeting_reminders.log'
    LOG_LEVEL = config('LOG_LEVEL', default='INFO')
    
    # Database/Storage (optional - for tracking sent reminders)
    REMINDERS_DB = 'reminders.json'

    NUM_EMAILS_TO_CHECK = config('NUM_EMAILS_TO_CHECK', default=2, cast=int)
    
    @staticmethod
    def validate():
        """Validate critical configuration"""
        required = {
            'EMAIL_ADDRESS': Config.EMAIL_ADDRESS,
            'EMAIL_PASSWORD': Config.EMAIL_PASSWORD,
            'TWILIO_ACCOUNT_SID': Config.TWILIO_ACCOUNT_SID,
            'TWILIO_AUTH_TOKEN': Config.TWILIO_AUTH_TOKEN,
            'TWILIO_PHONE_NUMBER': Config.TWILIO_PHONE_NUMBER
        }
        
        missing = [key for key, value in required.items() if not value]
        
        if missing:
            raise ValueError(f"Missing required configuration: {', '.join(missing)}")
        
        return True
