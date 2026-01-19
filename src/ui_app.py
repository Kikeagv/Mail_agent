import asyncio
from textual.app import App, ComposeResult
from textual.widgets import Header, Footer, Input, RichLog, LoadingIndicator
from textual.containers import Vertical
from textual.worker import Worker, WorkerState
from textual.message import Message

from src.config import ConfigManager
from src.agent import Agent
from src.ui_setup import SetupScreen

class ChatScreen(Vertical):
    """The main chat interface."""

    def compose(self) -> ComposeResult:
        yield RichLog(id="chat_log", highlight=True, markup=True, wrap=True)
        yield Input(placeholder="Ask about your emails...", id="user_input")

class MailAgentApp(App):
    CSS = """
    ChatScreen {
        height: 1fr;
    }
    RichLog {
        height: 1fr;
        border: solid green;
        background: $surface;
        padding: 1;
    }
    Input {
        dock: bottom;
        margin: 1;
    }
    """

    def __init__(self):
        super().__init__()
        self.config_manager = ConfigManager()
        self.agent = None

    def on_mount(self) -> None:
        if self.config_manager.load_config():
            self.init_agent()
        else:
            self.push_screen(SetupScreen())

    def on_config_saved(self, message: SetupScreen.ConfigSaved) -> None:
        """Called when setup is done."""
        self.config_manager.load_config()
        self.init_agent()

    def init_agent(self):
        try:
            self.agent = Agent(self.config_manager.config)
            self.mount_chat()
            self.query_one(RichLog).write("[bold green]Agent ready! Connected to Fastmail.[/]")
        except Exception as e:
            self.notify(f"Failed to init agent: {e}", severity="error")
            # If auth failed, show setup screen again after a short delay or immediately
            self.push_screen(SetupScreen())

    def mount_chat(self):
        if not self.query("ChatScreen"):
            self.mount(ChatScreen())

    async def on_input_submitted(self, message: Input.Submitted) -> None:
        if not self.agent:
            self.notify("Agent not initialized.", severity="error")
            return

        user_msg = message.value
        message.input.value = ""

        log = self.query_one(RichLog)
        log.write(f"[bold blue]You:[/]\n{user_msg}")
        log.write("\n[italic yellow]Thinking...[/]")

        # Run agent logic in a worker to avoid freezing UI
        self.run_worker(self.process_agent_response(user_msg), exclusive=True)

    async def process_agent_response(self, user_msg: str):
        log = self.query_one(RichLog)
        try:
            # We wrap the synchronous agent call in a thread
            loop = asyncio.get_running_loop()
            response = await loop.run_in_executor(None, self.agent.process_message, user_msg)

            # Remove "Thinking..." (Not easy in RichLog, so we just append response)
            # A better way would be to have a status bar or replace the last line,
            # but for now we just append.
            log.write(f"\n[bold green]Agent:[/]\n{response}\n")
        except Exception as e:
            log.write(f"\n[bold red]Error:[/]\n{e}\n")

if __name__ == "__main__":
    app = MailAgentApp()
    app.run()
