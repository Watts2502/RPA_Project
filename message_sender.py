from twilio.rest import Client
from datetime import datetime
import logging
from typing import Dict, List
from config import Config

class MessageSender:
    def __init__(self):
        self.config = Config()
        self.logger = logging.getLogger(__name__)
        
        # Initialize Twilio client
        try:
            self.client = Client(
                self.config.TWILIO_ACCOUNT_SID,
                self.config.TWILIO_AUTH_TOKEN
            )
            self.logger.info("Twilio client initialized successfully")
        except Exception as e:
            self.logger.error(f"Failed to initialize Twilio client: {e}")
            raise
    
    def format_reminder_message(self, meeting_details: Dict, days_before: int) -> str:
        subject = meeting_details.get('agenda', meeting_details.get('subject', 'Meeting'))
        meeting_date = meeting_details.get('datetime')
        venue = meeting_details.get('venue', 'TBD')
        attendees = meeting_details.get('attendees', [])
        
        if meeting_date:
            date_str = meeting_date.strftime('%A, %B %d, %Y at %I:%M %p')
        else:
            date_str = "Date TBD"
        
        # Format the message (keep it concise for SMS)
        if days_before == 0:
            reminder_text = "TODAY'S MEETING REMINDER"
        elif days_before == 1:
            reminder_text = "TOMORROW'S MEETING REMINDER"
        else:
            reminder_text = f"MEETING REMINDER ({days_before} days)"
        
        message = f"""{reminder_text}

Meeting: {subject}
When: {date_str}
Where: {venue}"""
        
        if attendees:
            attendee_list = ", ".join(attendees[:3])  # Limit to first 3
            if len(attendees) > 3:
                attendee_list += f" +{len(attendees) - 3} more"
            message += f"\nAttendees: {attendee_list}"
        
        message += "\n\nPlease be prepared and on time!"
        
        return message
    
    def send_sms(self, to_number: str, message: str) -> bool:
        try:
            self.logger.info(f"Sending SMS to {to_number} via Twilio...")
            
            message_obj = self.client.messages.create(
                body=message,
                from_=self.config.TWILIO_PHONE_NUMBER,
                to=to_number
            )
            
            self.logger.info(f"SMS sent successfully to {to_number}. SID: {message_obj.sid}")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to send SMS: {e}")
            return False
    
    def send_reminder(self, meeting_details: Dict, recipient_numbers: List[str], 
                     days_before: int) -> Dict:
        message = self.format_reminder_message(meeting_details, days_before)
        
        results = {
            'success': 0,
            'failed': 0,
            'message': message,
            'timestamp': datetime.now()
        }
        
        for number in recipient_numbers:
            success = self.send_sms(number, message)
            
            if success:
                results['success'] += 1
            else:
                results['failed'] += 1
        
        self.logger.info(
            f"Reminder sent: {results['success']} successful, "
            f"{results['failed']} failed"
        )
        
        return results


if __name__ == "__main__":
    # Test the message sender
    logging.basicConfig(level=logging.INFO)
    
    sender = MessageSender()
    
    # Test meeting details
    test_meeting = {
        'subject': 'Q4 Planning Meeting',
        'agenda': 'Quarterly Business Review',
        'datetime': datetime(2025, 11, 15, 14, 30),
        'venue': 'Conference Room A',
        'attendees': ['John Doe', 'Jane Smith', 'Bob Johnson']
    }
    
    # Format message
    message = sender.format_reminder_message(test_meeting, days_before=3)
    print("\n=== Test Reminder Message ===")
    print(message)
    
    # Send test SMS
    print("\n=== Sending test SMS ===")
    result = sender.send_reminder(test_meeting, ['+919876543210'], 3)
    print(f"Result: {result}")
