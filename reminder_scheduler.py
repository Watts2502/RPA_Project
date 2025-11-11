import json
import os
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import logging
from config import Config

class ReminderScheduler:
    def __init__(self, db_file: str = 'reminders.json'):
        self.db_file = db_file
        self.config = Config()
        self.logger = logging.getLogger(__name__)
        # Load existing reminders from storage
        self.reminders = self.load_reminders()

    def load_reminders(self) -> Dict:
        if os.path.exists(self.db_file):
            try:
                with open(self.db_file, 'r') as f:
                    data = json.load(f)
                    self.logger.info(f"Loaded {len(data)} reminders from storage")
                    return data
            except Exception as e:
                self.logger.error(f"Error loading reminders: {e}")
                return {}
        return {}

    def save_reminders(self):
        try:
            with open(self.db_file, 'w') as f:
                json.dump(self.reminders, f, indent=2, default=str)
            self.logger.info("Reminders saved to storage")
        except Exception as e:
            self.logger.error(f"Error saving reminders: {e}")

    def generate_reminder_id(self, meeting_details: Dict, days_before: int) -> str:
        email_id = meeting_details.get('email_id', 'unknown')
        meeting_date = meeting_details.get('datetime')
        if isinstance(meeting_date, datetime):
            date_str = meeting_date.isoformat()
        else:
            date_str = str(meeting_date)
        return f"{email_id}_{date_str}_{days_before}d"

    def calculate_reminder_times(self, meeting_datetime: datetime,
                                 intervals: List[int]) -> List[Dict]:
        reminder_times = []
        current_time = datetime.now()
        for days_before in intervals:
            # Calculate reminder time (9:00 AM that day)
            reminder_date = meeting_datetime - timedelta(days=days_before)
            if days_before == 0:
                reminder_time = datetime.now()
            else:
            # Schedule for 9:00 AM if prior days, as normal
                reminder_time = reminder_date.replace(hour=9, minute=0, second=0, microsecond=0)
            if reminder_time > current_time:
                # Always save as iso string for consistency
                reminder_times.append({
                    'days_before': days_before,
                    'send_at': reminder_time.isoformat(),
                    'status': 'scheduled'
                })
                self.logger.debug(f"Reminder scheduled for {reminder_time} ({days_before} days before)")
        return reminder_times

    def add_meeting_reminders(self, meeting_details: Dict,
                             recipient_numbers: List[str],
                             intervals: List[int] = [7, 3, 1, 0]) -> Dict:
        meeting_datetime = meeting_details.get('datetime')
        if isinstance(meeting_datetime, str):
            meeting_datetime = datetime.fromisoformat(meeting_datetime)
        if not meeting_datetime:
            self.logger.warning("No datetime in meeting details, cannot schedule reminders")
            return {'status': 'failed', 'reason': 'no_datetime'}
        reminder_times = self.calculate_reminder_times(meeting_datetime, intervals)
        if not reminder_times:
            self.logger.info("No future reminder times for this meeting")
            return {'status': 'skipped', 'reason': 'no_future_reminders'}
        meeting_id = meeting_details.get('email_id', str(datetime.now().timestamp()))
        self.reminders[meeting_id] = {
            'meeting_details': {
                'subject': meeting_details.get('subject'),
                'agenda': meeting_details.get('agenda'),
                'datetime': meeting_datetime.isoformat(),
                'venue': meeting_details.get('venue'),
                'attendees': meeting_details.get('attendees', [])
            },
            'recipients': recipient_numbers,
            'reminders': reminder_times,
            'created_at': datetime.now().isoformat()
        }
        self.save_reminders()
        self.logger.info(f"Added {len(reminder_times)} reminders for meeting: {meeting_details.get('subject')}")
        return {
            'status': 'success',
            'meeting_id': meeting_id,
            'reminders_scheduled': len(reminder_times)
        }

    def get_pending_reminders(self) -> List[Dict]:
        current_time = datetime.now()
        pending = []
        for meeting_id, data in self.reminders.items():
            for reminder in data.get('reminders', []):
                send_at = reminder['send_at']
                if isinstance(send_at, str):
                    send_at_dt = datetime.fromisoformat(send_at)
                else:
                    send_at_dt = send_at
                status = reminder.get('status', 'scheduled')
                time_diff = (current_time - send_at_dt).total_seconds()
                if status == 'scheduled' and -300 <= time_diff <= 900:
                    pending.append({
                        'meeting_id': meeting_id,
                        'meeting_details': data['meeting_details'],
                        'recipients': data['recipients'],
                        'days_before': reminder['days_before'],
                        'send_at': send_at_dt
                    })
        return pending

    def mark_reminder_sent(self, meeting_id: str, days_before: int):
        if meeting_id in self.reminders:
            for reminder in self.reminders[meeting_id].get('reminders', []):
                if reminder['days_before'] == days_before:
                    reminder['status'] = 'sent'
                    reminder['sent_at'] = datetime.now().isoformat()
            self.save_reminders()
            self.logger.info(f"Marked reminder as sent: {meeting_id} ({days_before}d)")

    def cleanup_old_reminders(self, days_old: int = 30):
        current_time = datetime.now()
        removed_count = 0
        meetings_to_remove = []
        for meeting_id, data in self.reminders.items():
            meeting_datetime = data['meeting_details']['datetime']
            if isinstance(meeting_datetime, str):
                meeting_datetime = datetime.fromisoformat(meeting_datetime)
            if (current_time - meeting_datetime).days > days_old:
                meetings_to_remove.append(meeting_id)
        for meeting_id in meetings_to_remove:
            del self.reminders[meeting_id]
            removed_count += 1
        if removed_count > 0:
            self.save_reminders()
            self.logger.info(f"Cleaned up {removed_count} old reminders")
        return removed_count

    def get_upcoming_meetings(self, days_ahead: int = 14) -> List[Dict]:
        current_time = datetime.now()
        future_time = current_time + timedelta(days=days_ahead)
        upcoming = []
        for meeting_id, data in self.reminders.items():
            meeting_datetime = data['meeting_details']['datetime']
            if isinstance(meeting_datetime, str):
                meeting_datetime = datetime.fromisoformat(meeting_datetime)
            if current_time <= meeting_datetime <= future_time:
                upcoming.append({
                    'meeting_id': meeting_id,
                    'meeting_details': data['meeting_details'],
                    'days_until': (meeting_datetime - current_time).days
                })
        upcoming.sort(key=lambda x: x['meeting_details']['datetime'])
        return upcoming

    def shutdown(self):
        self.logger.info("Reminder Scheduler shutdown")


if __name__ == "__main__":
    # Test the scheduler
    logging.basicConfig(level=logging.INFO)
    
    scheduler = ReminderScheduler()
    
    # Test meeting
    test_meeting = {
        'email_id': 'test123',
        'subject': 'Team Standup',
        'agenda': 'Daily sync meeting',
        'datetime': datetime.now() + timedelta(days=5),
        'venue': 'Virtual - Zoom',
        'attendees': ['Alice', 'Bob']
    }
    
    # Add reminders
    result = scheduler.add_meeting_reminders(
        test_meeting,
        recipient_numbers=['+1234567890'],
        intervals=[7, 3, 1]
    )
    
    print(f"\nScheduling result: {result}")
    
    # Get upcoming meetings
    upcoming = scheduler.get_upcoming_meetings()
    print(f"\nUpcoming meetings: {len(upcoming)}")
    
    for meeting in upcoming:
        print(f"- {meeting['meeting_details']['subject']} in {meeting['days_until']} days")