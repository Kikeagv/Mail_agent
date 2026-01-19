import json
from typing import List, Dict, Callable, Any
from src.config import ConfigModel
from src.jmap_client import JMAPClient
from src.llm_client import LLMClient

class Agent:
    def __init__(self, config: ConfigModel):
        self.config = config
        self.jmap = JMAPClient(config)
        self.llm = LLMClient(config)
        self.history: List[Dict] = [
            {"role": "system", "content": "You are a helpful email assistant. You can read, search, send, and delete emails using the provided tools. Always verify important actions like deleting. When listing emails, you get a summary. If the user asks for details, use read_email."}
        ]

    def process_message(self, user_message: str) -> str:
        """
        Main loop:
        1. Add user message to history.
        2. Call LLM.
        3. If tool call -> execute tool -> add result -> Call LLM again.
        4. If content -> return content.
        """
        self.history.append({"role": "user", "content": user_message})

        while True:
            response_message = self.llm.chat(self.history)

            # Check for tool calls
            tool_calls = response_message.get("tool_calls")

            if tool_calls:
                # Add the assistant's message with tool calls to history
                self.history.append(response_message)

                for tool_call in tool_calls:
                    function_name = tool_call["function"]["name"]
                    arguments = json.loads(tool_call["function"]["arguments"])
                    tool_call_id = tool_call["id"]

                    tool_result = self._execute_tool(function_name, arguments)

                    # Append tool result to history
                    self.history.append({
                        "role": "tool",
                        "tool_call_id": tool_call_id,
                        "name": function_name,
                        "content": json.dumps(tool_result)
                    })
            else:
                # Final response from assistant
                content = response_message.get("content")
                self.history.append(response_message)
                return content

    def _execute_tool(self, name: str, args: Dict) -> Any:
        try:
            if name == "list_emails":
                return self.jmap.list_emails(query=args.get("query", ""), limit=args.get("limit", 10))
            elif name == "read_email":
                return self.jmap.get_email_details(email_ids=args.get("email_ids"))
            elif name == "send_email":
                return self.jmap.send_email(to_email=args["to_email"], subject=args["subject"], body=args["body"])
            elif name == "draft_email":
                return self.jmap.draft_email(to_email=args["to_email"], subject=args["subject"], body=args["body"])
            elif name == "delete_email":
                return self.jmap.delete_email(email_id=args["email_id"])
            else:
                return f"Error: Unknown tool {name}"
        except Exception as e:
            return f"Error executing tool {name}: {str(e)}"
