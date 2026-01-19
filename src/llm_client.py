import requests
import json
from typing import List, Dict, Any, Optional
from src.config import ConfigModel

class LLMClient:
    def __init__(self, config: ConfigModel):
        self.config = config
        self.tools = self._define_tools()

    def _define_tools(self) -> List[Dict]:
        return [
            {
                "type": "function",
                "function": {
                    "name": "list_emails",
                    "description": "Search for emails or list the latest ones. Use this to find emails from a specific person, about a specific subject, or just to see what's new.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "query": {
                                "type": "string",
                                "description": "Search query text (e.g., 'from:john', 'subject:meeting', 'invoice'). Leave empty to list latest emails."
                            },
                            "limit": {
                                "type": "integer",
                                "description": "Number of emails to return. Default is 10."
                            }
                        },
                        "required": []
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "read_email",
                    "description": "Read the full content (body) of specific emails. You need the email ID from list_emails first.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "email_ids": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": "List of email IDs to read."
                            }
                        },
                        "required": ["email_ids"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "send_email",
                    "description": "Send a new email to someone.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "to_email": {
                                "type": "string",
                                "description": "Recipient email address."
                            },
                            "subject": {
                                "type": "string",
                                "description": "Subject of the email."
                            },
                            "body": {
                                "type": "string",
                                "description": "Body content of the email."
                            }
                        },
                        "required": ["to_email", "subject", "body"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "draft_email",
                    "description": "Create a draft email without sending it.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "to_email": {
                                "type": "string",
                                "description": "Recipient email address."
                            },
                            "subject": {
                                "type": "string",
                                "description": "Subject of the email."
                            },
                            "body": {
                                "type": "string",
                                "description": "Body content of the email."
                            }
                        },
                        "required": ["to_email", "subject", "body"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "delete_email",
                    "description": "Delete an email (move to Trash).",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "email_id": {
                                "type": "string",
                                "description": "ID of the email to delete."
                            }
                        },
                        "required": ["email_id"]
                    }
                }
            }
        ]

    def chat(self, messages: List[Dict]) -> Dict:
        """
        Sends messages to LLM and returns the response object.
        The response might contain content or tool_calls.
        """
        headers = {
            "Authorization": f"Bearer {self.config.openai_api_key}",
            "Content-Type": "application/json"
        }

        payload = {
            "model": self.config.model_name,
            "messages": messages,
            "tools": self.tools,
            "tool_choice": "auto"
        }

        try:
            # Handle slight variations in OpenAI compatible endpoints
            url = f"{self.config.openai_base_url.rstrip('/')}/chat/completions"

            response = requests.post(url, headers=headers, json=payload)
            response.raise_for_status()

            data = response.json()
            return data["choices"][0]["message"]

        except Exception as e:
            print(f"LLM Error: {e}")
            return {"role": "assistant", "content": f"Error communicating with LLM: {str(e)}"}
