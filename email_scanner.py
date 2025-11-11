import imaplib
import email
from email.header import decode_header
import logging
from typing import List, Dict
from config import Config

class EmailScanner:    
    def __init__(self):
        self.config = Config()
        self.imap = None
        self.logger = logging.getLogger(__name__)
        
    def connect(self):
        try:
            self.logger.info(f"Connecting to {self.config.IMAP_SERVER}...")
            self.imap = imaplib.IMAP4_SSL(self.config.IMAP_SERVER, self.config.IMAP_PORT)
            self.imap.login(self.config.EMAIL_ADDRESS, self.config.EMAIL_PASSWORD)
            self.logger.info("Successfully connected to email server")
            return True
        except Exception as e:
            self.logger.error(f"Failed to connect to email server: {e}")
            return False
    
    def disconnect(self):
        if self.imap:
            try:
                self.imap.close()
                self.imap.logout()
                self.logger.info("Disconnected from email server")
            except Exception as e:
                self.logger.error(f"Error disconnecting: {e}")
    
    def decode_header_value(self, value):
        if value is None:
            return ""
        
        decoded_parts = decode_header(value)
        decoded_string = ""
        
        for part, encoding in decoded_parts:
            if isinstance(part, bytes):
                try:
                    decoded_string += part.decode(encoding or 'utf-8')
                except:
                    decoded_string += part.decode('utf-8', errors='ignore')
            else:
                decoded_string += str(part)
        
        return decoded_string
    
    def get_email_body(self, msg):
        body = ""
        
        if msg.is_multipart():
            for part in msg.walk():
                content_type = part.get_content_type()
                content_disposition = str(part.get("Content-Disposition"))
                
                try:
                    if content_type == "text/plain" and "attachment" not in content_disposition:
                        body = part.get_payload(decode=True).decode('utf-8', errors='ignore')
                        break
                    elif content_type == "text/html" and not body:
                        body = part.get_payload(decode=True).decode('utf-8', errors='ignore')
                except Exception as e:
                    self.logger.warning(f"Error extracting body part: {e}")
                    continue
        else:
            try:
                body = msg.get_payload(decode=True).decode('utf-8', errors='ignore')
            except Exception as e:
                self.logger.warning(f"Error extracting simple body: {e}")
        
        return body
    
    def search_meeting_emails(self, days_back=1) -> List[Dict]:
        if not self.imap:
            self.logger.error("Not connected to email server")
            return []
        
        emails = []
        
        try:
            # Select inbox
            self.imap.select('INBOX')
            
            # Search for unread or recent emails
            status, messages = self.imap.search(None, 'ALL')
            
            if status != 'OK':
                self.logger.error("Failed to search emails")
                return []
            
            message_ids = messages[0].split()
            
            # Limit to recent emails (last N messages)
            recent_ids = message_ids[-self.config.NUM_EMAILS_TO_CHECK:] if len(message_ids) > self.config.NUM_EMAILS_TO_CHECK else message_ids
            
            self.logger.info(f"Found {len(recent_ids)} recent emails to process")
            
            for msg_id in recent_ids:
                try:
                    # Fetch email
                    status, msg_data = self.imap.fetch(msg_id, '(RFC822)')
                    
                    if status != 'OK':
                        continue
                    
                    # Parse email
                    for response_part in msg_data:
                        if isinstance(response_part, tuple):
                            msg = email.message_from_bytes(response_part[1])
                            
                            # Extract headers
                            subject = self.decode_header_value(msg.get('Subject', ''))
                            from_addr = self.decode_header_value(msg.get('From', ''))
                            date = msg.get('Date', '')
                            
                            # Check if email contains meeting keywords
                            subject_lower = subject.lower()
                            body = self.get_email_body(msg)
                            body_lower = body.lower()
                            
                            is_meeting_email = any(keyword.lower() in subject_lower or 
                                                   keyword.lower() in body_lower
                                                   for keyword in self.config.EMAIL_KEYWORDS)
                            
                            if is_meeting_email:
                                email_data = {
                                    'id': msg_id.decode(),
                                    'subject': subject,
                                    'from': from_addr,
                                    'date': date,
                                    'body': body
                                }
                                
                                emails.append(email_data)
                                self.logger.info(f"Found meeting email: {subject}")
                
                except Exception as e:
                    self.logger.error(f"Error processing message {msg_id}: {e}")
                    continue
            
            self.logger.info(f"Extracted {len(emails)} meeting-related emails")
            
        except Exception as e:
            self.logger.error(f"Error searching emails: {e}")
        
        return emails
    
    def __enter__(self):
        self.connect()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.disconnect()


if __name__ == "__main__":
    # Test the email scanner
    logging.basicConfig(level=logging.INFO)
    
    with EmailScanner() as scanner:
        emails = scanner.search_meeting_emails()
        print(f"Found {len(emails)} meeting emails")
        for email_data in emails[:3]:
            print(f"\nSubject: {email_data['subject']}")
            print(f"From: {email_data['from']}")
            print(f"Body preview: {email_data['body'][:200]}...")