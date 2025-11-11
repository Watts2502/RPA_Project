import re
import spacy
from dateparser.search import search_dates
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import logging

class MeetingExtractor:
    def __init__(self):
        self.logger = logging.getLogger(__name__)
        try:
            self.nlp = spacy.load("en_core_web_sm")
            self.logger.info("Loaded spaCy model successfully")
        except OSError:
            self.logger.warning("spaCy model not found. Run: python -m spacy download en_core_web_sm")
            self.nlp = None

    def extract_dates(self, text: str) -> List[Dict]:
        dates = []
        try:
            date_results = search_dates(
                text,
                settings={
                    'PREFER_DATES_FROM': 'future',
                    'RETURN_AS_TIMEZONE_AWARE': False
                }
            )
            if date_results:
                for match, dt in date_results:
                    if isinstance(dt, datetime):
                        dates.append({'text': match, 'datetime': dt})
        except Exception as e:
            self.logger.error(f"Date extraction error: {e}")
        return dates

    def extract_attendees(self, text: str) -> List[str]:
        attendees = []

        # Regex for attendee lines
        match = re.search(r'(Attendees?|Participants?|Attending)[:\- ]+([^\n]+)', text, re.IGNORECASE)
        if match:
            names = match.group(2)
            split_names = re.split(r',|\band\b', names)
            attendees += [name.strip() for name in split_names if name.strip()]
            attendees = list(dict.fromkeys(attendees))

        # fallback to spaCy if regex didn't find any
        if not attendees and self.nlp:
            try:
                doc = self.nlp(text)
                known_platforms = {'Zoom', 'Teams', 'Google Meet', 'Microsoft Teams', 'Skype', 'WebEx'}
                for ent in doc.ents:
                    if ent.label_ == "PERSON" and ent.text not in known_platforms:
                        attendees.append(ent.text)
                attendees = list(dict.fromkeys(attendees))
            except Exception as e:
                self.logger.error(f"Error extracting attendees: {e}")

        self.logger.debug(f"Extracted attendees: {attendees}")
        return attendees

    def extract_venue(self, text: str) -> Optional[str]:
        # Regex for venue/room/location
        venue_line = re.search(r'(Venue|Location|Meeting (in|at))[:\- ]+([^\n]+)', text, re.IGNORECASE)
        if venue_line:
            venue = venue_line.group(3).strip()
            if len(venue) < 100:
                return venue

        # Heuristic for common virtual room names/platforms
        platforms = ['Zoom', 'Teams', 'Google Meet', 'Microsoft Teams', 'Skype', 'WebEx', 'auditorium', 'room']
        for p in platforms:
            pat = re.search(rf'{p}\s*[a-zA-Z0-9\-]*', text, re.IGNORECASE)
            if pat:
                return pat.group(0).strip()

        # spaCy NER fallback
        if self.nlp:
            try:
                doc = self.nlp(text)
                for ent in doc.ents:
                    if ent.label_ in ["FAC", "ORG", "GPE"] and 3 < len(ent.text) < 60:
                        return ent.text.strip()
            except Exception as e:
                self.logger.error(f"Venue extraction with spaCy failed: {e}")
        return None

    def extract_meeting_details(self, email: Dict) -> Dict:
        # Get main fields
        body = email.get('body', '')
        subject = email.get('subject', '')

        # Extract date/datetime
        all_dates = self.extract_dates(body)
        main_datetime = None
        date_text = None
        if all_dates:
            main = max(all_dates, key=lambda d: d['datetime'])  # Latest date in email for demo case
            main_datetime = main['datetime']
            date_text = main['text']

        # Extract attendees and venue
        attendees = self.extract_attendees(body + "\n" + subject)
        venue = self.extract_venue(body + "\n" + subject)

        # Agenda extraction (grab subject or agenda line)
        agenda_match = re.search(r'Agenda[:\- ]+([^\n]+)', body, re.IGNORECASE)
        if agenda_match:
            agenda = agenda_match.group(1).strip()
        else:
            agenda = subject

        extracted = {
            'email_id': email.get('id', ''),
            'subject': subject,
            'from': email.get('from', ''),
            'datetime': main_datetime,
            'date_text': date_text,
            'attendees': attendees,
            'venue': venue,
            'agenda': agenda,
            'extracted_at': datetime.now(),
            'raw_dates': all_dates
        }
        self.logger.info(f"Extracted details: {extracted}")
        return extracted
