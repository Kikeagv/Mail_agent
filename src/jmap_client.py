import requests
import json
from typing import Dict, Any, List, Optional
from src.config import ConfigModel

class JMAPClient:
    def __init__(self, config: ConfigModel):
        self.config = config
        self.session = None
        self.account_id = None
        self.api_url = None
        self._init_session()

    def _init_session(self):
        """Initializes the JMAP session to get account ID and API URL."""
        headers = {
            "Authorization": f"Bearer {self.config.fastmail_token}",
            "Content-Type": "application/json"
        }
        try:
            response = requests.get(self.config.jmap_url, headers=headers)
            response.raise_for_status()
            self.session = response.json()

            # Get the primary account ID (assuming it's a mail account)
            # JMAP session object has an "accounts" object. We look for the one that has "urn:ietf:params:jmap:mail" capability.
            self.account_id = self.session.get("primaryAccounts", {}).get("urn:ietf:params:jmap:mail")

            if not self.account_id:
                # Fallback: take the first account that supports mail
                for acc_id, acc_data in self.session.get("accounts", {}).items():
                    if "urn:ietf:params:jmap:mail" in acc_data.get("accountCapabilities", {}):
                        self.account_id = acc_id
                        break

            if not self.account_id:
                raise ValueError("No mail account found in JMAP session.")

            self.api_url = self.session.get("apiUrl")

        except Exception as e:
            print(f"Failed to initialize JMAP session: {e}")
            raise

    def get_account_id(self) -> str:
        if not self.account_id:
            self._init_session()
        return self.account_id

    def _make_request(self, method_calls: List[List[Any]]) -> Dict:
        """Helper to send a JMAP request."""
        if not self.api_url:
            self._init_session()

        headers = {
            "Authorization": f"Bearer {self.config.fastmail_token}",
            "Content-Type": "application/json"
        }

        payload = {
            "using": ["urn:ietf:params:jmap:core", "urn:ietf:params:jmap:mail"],
            "methodCalls": method_calls
        }

        response = requests.post(self.api_url, headers=headers, json=payload)
        response.raise_for_status()
        return response.json()

    def list_emails(self, query: str = "", limit: int = 20) -> List[Dict]:
        """
        Searches for emails using JMAP Filter.
        If query is empty, lists latest emails.
        Returns a list of email objects (id, threadId, subject, from, receivedAt).
        """

        # 1. Email/query: search for IDs
        # Construct filter based on query string if provided
        # For simplicity, we'll do a text search on "text" property if query is present

        filter_condition = {}
        if query:
            filter_condition = {"text": query}

        # Sort by date descending
        sort_condition = [{"property": "receivedAt", "isAscending": False}]

        method_call_query = [
            "Email/query",
            {
                "accountId": self.account_id,
                "filter": filter_condition if filter_condition else None,
                "sort": sort_condition,
                "limit": limit
            },
            "a" # method call ID
        ]

        # 2. Email/get: fetch details for the IDs found
        # We use a back-reference to the result of method call "a"
        method_call_get = [
            "Email/get",
            {
                "accountId": self.account_id,
                "ids": {
                    "resultOf": "a",
                    "name": "Email/query",
                    "path": "/ids"
                },
                "properties": ["id", "threadId", "subject", "from", "receivedAt", "preview"]
            },
            "b"
        ]

        response = self._make_request([method_call_query, method_call_get])

        # Parse response
        # We expect a response with "methodResponses"
        # We need the result of method "b" (Email/get)

        email_list = []

        for method_response in response.get("methodResponses", []):
            method_name, data, method_id = method_response
            if method_name == "Email/get" and method_id == "b":
                email_list = data.get("list", [])
                break
            if method_name == "error":
                print(f"JMAP Error: {data}")

        return email_list

    def get_email_details(self, email_ids: List[str]) -> List[Dict]:
        """Fetches full details for specific email IDs, including body."""
        method_call_get = [
            "Email/get",
            {
                "accountId": self.account_id,
                "ids": email_ids,
                "properties": ["id", "subject", "from", "to", "cc", "bcc", "receivedAt", "bodyValues", "textBody", "htmlBody"]
            },
            "a"
        ]

        response = self._make_request([method_call_get])

        emails = []
        for method_response in response.get("methodResponses", []):
            method_name, data, method_id = method_response
            if method_name == "Email/get" and method_id == "a":
                emails = data.get("list", [])
                break

        # Process body to be readable text
        for email in emails:
            body_text = ""
            # Try to get text body first
            text_parts = email.get("textBody", [])
            if text_parts:
                for part in text_parts:
                    part_id = part.get("partId")
                    if part_id:
                        body_val = email.get("bodyValues", {}).get(part_id, {})
                        body_text += body_val.get("value", "") + "\n"
            else:
                 # Fallback to HTML body
                 html_parts = email.get("htmlBody", [])
                 for part in html_parts:
                    part_id = part.get("partId")
                    if part_id:
                        body_val = email.get("bodyValues", {}).get(part_id, {})
                        body_text += body_val.get("value", "") + "\n"

            email["body"] = body_text.strip()

        return emails

    def send_email(self, to_email: str, subject: str, body: str) -> Dict:
        """Sends an email."""

        # 1. Create the email object (draft)
        # JMAP submission requires creating an email in Drafts/Outbox and then submitting it.
        # However, many JMAP implementations allow Email/set + EmailSubmission/set in one go.

        # We need to find the "Sent" and "Drafts" mailbox IDs usually, but JMAP allows specifying "mailboxIds"
        # For simplicity, we just create the email.

        # Construct the email structure
        email_object = {
            "from": [{"email": self.get_identity_email()}], # Ideally we fetch the user's email
            "to": [{"email": to_email}],
            "subject": subject,
            "bodyValues": {
                "body": {"value": body, "isEncodingProblem": False, "isTruncated": False}
            },
            "textBody": [{"partId": "body", "type": "text/plain"}]
        }

        # 2. Email/set to create the message
        method_call_create = [
            "Email/set",
            {
                "accountId": self.account_id,
                "create": {
                    "draft_creation": email_object
                }
            },
            "a"
        ]

        # 3. EmailSubmission/set to send it
        method_call_submit = [
            "EmailSubmission/set",
            {
                "accountId": self.account_id,
                # "onSuccessDestroyEmail": ... we skip this for now to be safe
                "create": {
                    "send_it": {
                        "emailId": {
                            "resultOf": "a",
                            "name": "Email/set",
                            "path": "/created/draft_creation/id"
                        },
                        "identityId": self.get_identity_id()
                    }
                }
            },
            "b"
        ]

        # Note: We need Identity ID for submission.
        # Let's add a helper to fetch identity.

        response = self._make_request([method_call_create, method_call_submit])
        return response

    def draft_email(self, to_email: str, subject: str, body: str) -> Dict:
        """Creates a draft email."""
        # We need the Drafts mailbox ID.
        drafts_mailbox_id = self.get_mailbox_id_by_role("drafts")

        email_object = {
            "from": [{"email": self.get_identity_email()}],
            "to": [{"email": to_email}],
            "subject": subject,
            "mailboxIds": {drafts_mailbox_id: True} if drafts_mailbox_id else {},
            "bodyValues": {
                "body": {"value": body, "isEncodingProblem": False, "isTruncated": False}
            },
            "textBody": [{"partId": "body", "type": "text/plain"}]
        }

        method_call_create = [
            "Email/set",
            {
                "accountId": self.account_id,
                "create": {
                    "new_draft": email_object
                }
            },
            "a"
        ]

        response = self._make_request([method_call_create])
        return response

    def delete_email(self, email_id: str) -> Dict:
        """Moves an email to Trash (or destroys it if already in Trash)."""

        # Ideally move to Trash mailbox
        trash_mailbox_id = self.get_mailbox_id_by_role("trash")

        if trash_mailbox_id:
            # Update the email to be in Trash only
            method_call_update = [
                "Email/set",
                {
                    "accountId": self.account_id,
                    "update": {
                        email_id: {
                            "mailboxIds": {trash_mailbox_id: True}
                        }
                    }
                },
                "a"
            ]
        else:
            # Destroy if no trash folder (unlikely)
            method_call_update = [
                "Email/set",
                {
                    "accountId": self.account_id,
                    "destroy": [email_id]
                },
                "a"
            ]

        response = self._make_request([method_call_update])
        return response

    # --- Helper methods ---

    def get_mailbox_id_by_role(self, role: str) -> Optional[str]:
        """Finds a mailbox ID by its role (inbox, drafts, trash, sent)."""
        method_call = [
            "Mailbox/query",
            {
                "accountId": self.account_id,
                "filter": {"role": role}
            },
            "a"
        ]
        response = self._make_request([method_call])

        for method_response in response.get("methodResponses", []):
            name, data, _ = method_response
            if name == "Mailbox/query":
                ids = data.get("ids", [])
                if ids:
                    return ids[0]
        return None

    def get_identity_id(self) -> str:
        """Fetches the default identity ID for sending."""
        # Only fetch if we don't have it cached? For now, fetch every time or simple cache.
        if hasattr(self, "_identity_id") and self._identity_id:
            return self._identity_id

        method_call = [
            "Identity/get",
            {
                "accountId": self.account_id,
            },
            "a"
        ]
        response = self._make_request([method_call])

        for method_response in response.get("methodResponses", []):
            name, data, _ = method_response
            if name == "Identity/get":
                list_data = data.get("list", [])
                if list_data:
                    # Pick the first one or the one matching "maySend"
                    self._identity_id = list_data[0]["id"]
                    self._identity_email = list_data[0]["email"]
                    return self._identity_id

        raise ValueError("No Identity found for sending email.")

    def get_identity_email(self) -> str:
        if not hasattr(self, "_identity_email"):
            self.get_identity_id()
        return self._identity_email
