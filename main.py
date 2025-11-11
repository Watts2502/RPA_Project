import logging
import time
from datetime import datetime
import schedule
from config import Config
from email_scanner import EmailScanner
from meeting_extractor import MeetingExtractor
from reminder_scheduler import ReminderScheduler
from message_sender import MessageSender

class MeetingReminderBot:
    def __init__(self):
        # Setup logging
        self.setup_logging()
        self.logger = logging.getLogger(__name__)
        
        # Initialize configuration
        try:
            self.config = Config()
            self.config.validate()
            self.logger.info("Configuration validated successfully")
        except ValueError as e:
            self.logger.error(f"Configuration error: {e}")
            raise
        
        # Initialize components
        self.email_scanner = EmailScanner()
        self.meeting_extractor = MeetingExtractor()
        self.reminder_scheduler = ReminderScheduler(db_file=self.config.REMINDERS_DB)
        self.message_sender = MessageSender()
        
        self.logger.info("Meeting Reminder Bot initialized")
    
    def setup_logging(self):
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler('meeting_reminders.log'),
                logging.StreamHandler()
            ]
        )
    
    def scan_and_process_emails(self):
        self.logger.info("Starting email scan...")
        
        try:
            # Connect and scan emails
            with self.email_scanner as scanner:
                emails = scanner.search_meeting_emails(days_back=1)
            
            self.logger.info(f"Found {len(emails)} meeting-related emails")
            
            # Extract meeting details from each email
            processed_count = 0
            for email_data in emails:
                try:
                    # Extract meeting details
                    meeting_details = self.meeting_extractor.extract_meeting_details(email_data)
                    
                    # Only schedule if we have a datetime
                    if meeting_details.get('datetime'):
                        # Use DEFAULT_RECIPIENT from config (.env value)
                        recipient_numbers = [self.config.DEFAULT_RECIPIENT]
                        
                        result = self.reminder_scheduler.add_meeting_reminders(
                            meeting_details,
                            recipient_numbers,
                            intervals=self.config.REMINDER_INTERVALS
                        )
                        
                        if result['status'] == 'success':
                            processed_count += 1
                            self.logger.info(f"Scheduled reminders for: {meeting_details['subject']}")
                    else:
                        self.logger.warning(f"No datetime found for: {email_data['subject']}")
                
                except Exception as e:
                    self.logger.error(f"Error processing email: {e}")
                    continue
            
            self.logger.info(f"Processed {processed_count} meetings")
            
        except Exception as e:
            self.logger.error(f"Error in email scanning: {e}")
    
    def send_pending_reminders(self):
        self.logger.info("Checking for pending reminders...")
        
        try:
            # Get reminders that need to be sent
            pending_reminders = self.reminder_scheduler.get_pending_reminders()
            
            if not pending_reminders:
                self.logger.info("No pending reminders at this time")
                return
            
            self.logger.info(f"Found {len(pending_reminders)} pending reminders")
            
            # Send each reminder
            for reminder in pending_reminders:
                try:
                    meeting_id = reminder['meeting_id']
                    meeting_details = reminder['meeting_details']
                    recipients = reminder['recipients']
                    days_before = reminder['days_before']
                    
                    # Convert datetime string back to datetime object
                    meeting_details['datetime'] = datetime.fromisoformat(meeting_details['datetime'])
                    
                    # Send reminder via SMS Gateway (Android phone)
                    result = self.message_sender.send_reminder(
                        meeting_details=meeting_details,
                        recipient_numbers=recipients,
                        days_before=days_before
                    )
                    
                    if result['success'] > 0:
                        # Mark as sent
                        self.reminder_scheduler.mark_reminder_sent(meeting_id, days_before)
                        self.logger.info(f"Reminder sent successfully for: {meeting_details['subject']}")
                    else:
                        self.logger.error(f"Failed to send reminder for: {meeting_details['subject']}")
                
                except Exception as e:
                    self.logger.error(f"Error sending reminder: {e}")
                    continue
        
        except Exception as e:
            self.logger.error(f"Error checking pending reminders: {e}")
    
    def cleanup(self):
        self.logger.info("Running cleanup...")
        removed = self.reminder_scheduler.cleanup_old_reminders(days_old=30)
        self.logger.info(f"Cleanup complete. Removed {removed} old reminders")
    
    def show_status(self):
        upcoming = self.reminder_scheduler.get_upcoming_meetings(days_ahead=14)
        
        print("\n" + "="*60)
        print("MEETING REMINDER BOT - STATUS")
        print("="*60)
        print(f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"Upcoming meetings (next 14 days): {len(upcoming)}")
        print("-"*60)
        
        if upcoming:
            for meeting in upcoming[:5]:  # Show first 5
                details = meeting['meeting_details']
                days = meeting['days_until']
                print(f"• {details['subject']}")
                print(f"  Date: {details['datetime']}")
                print(f"  Days until: {days}")
                print()
        else:
            print("No upcoming meetings scheduled")
        
        print("="*60 + "\n")
    
    def run_once(self):
        self.logger.info("Running bot cycle...")
        
        # Scan emails and process new meetings
        self.scan_and_process_emails()
        
        # Send pending reminders
        self.send_pending_reminders()
        
        # Cleanup old data
        self.cleanup()
        
        # Show status
        self.show_status()
    
    def run_scheduled(self):
        self.logger.info("Starting scheduled bot...")
        
        # Schedule email scanning (configurable interval from config, default 1 hour)
        check_interval_minutes = self.config.CHECK_EMAIL_INTERVAL
        schedule.every(check_interval_minutes).minutes.do(self.scan_and_process_emails)
        
        # Check for pending reminders every 5 minutes
        schedule.every(5).minutes.do(self.send_pending_reminders)
        
        # Cleanup once a day
        schedule.every().day.at("02:00").do(self.cleanup)
        
        # Show status every 6 hours
        schedule.every(6).hours.do(self.show_status)
        
        # Run immediately once
        self.run_once()
        
        # Keep running
        try:
            while True:
                schedule.run_pending()
                time.sleep(60)  # Check every minute
        
        except KeyboardInterrupt:
            self.logger.info("Bot stopped by user")
            self.reminder_scheduler.shutdown()


def main():
    print("""
        AUTOMATED MEETING REMINDER SYSTEM (SMS Gateway)
        Scans emails → Extracts meetings → Sends SMS reminders
    """)
    
    try:
        # Initialize bot
        bot = MeetingReminderBot()
        
        # Ask user for run mode
        print("\nSelect run mode:")
        print("1. Run once (scan emails and check reminders now)")
        print("2. Run scheduled (continuous operation)")
        
        choice = input("\nEnter choice (1 or 2): ").strip()
        
        if choice == '1':
            bot.run_once()
            print("\nBot cycle complete!")
        elif choice == '2':
            print("\nStarting scheduled bot... Press Ctrl+C to stop")
            bot.run_scheduled()
        else:
            print("Invalid choice. Exiting.")
    
    except Exception as e:
        print(f"\nError: {e}")
        logging.error(f"Fatal error: {e}")


if __name__ == "__main__":
    main()
