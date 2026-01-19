from textual.app import ComposeResult
from textual.screen import Screen
from textual.widgets import Input, Button, Label, Header, Footer
from textual.containers import Container, Vertical
from textual.message import Message
from src.config import ConfigManager, ConfigModel

class SetupScreen(Screen):
    CSS = """
    SetupScreen {
        align: center middle;
    }
    Container {
        width: 60;
        height: auto;
        border: solid green;
        padding: 1 2;
        background: $surface;
    }
    Label {
        margin-top: 1;
    }
    Input {
        margin-bottom: 1;
    }
    Button {
        width: 100%;
        margin-top: 2;
    }
    """

    def compose(self) -> ComposeResult:
        yield Header()
        with Container():
            yield Label("Fastmail API Token:")
            yield Input(placeholder="fmu-...", id="fm_token", password=True)

            yield Label("OpenAI Base URL:")
            yield Input(value="https://api.openai.com/v1", id="openai_url")

            yield Label("OpenAI API Key:")
            yield Input(placeholder="sk-...", id="openai_key", password=True)

            yield Label("Model Name:")
            yield Input(value="gpt-4o", id="model_name")

            yield Button("Save & Start", variant="primary", id="save_btn")
        yield Footer()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "save_btn":
            fm_token = self.query_one("#fm_token", Input).value
            openai_url = self.query_one("#openai_url", Input).value
            openai_key = self.query_one("#openai_key", Input).value
            model_name = self.query_one("#model_name", Input).value

            if not fm_token or not openai_key:
                self.notify("Please fill in required fields (Token & Key)", severity="error")
                return

            config = ConfigModel(
                fastmail_token=fm_token,
                openai_base_url=openai_url,
                openai_api_key=openai_key,
                model_name=model_name
            )

            manager = ConfigManager()
            manager.save_config(config)

            self.app.pop_screen() # Close setup screen
            # Trigger app initialization or callback
            self.post_message(self.ConfigSaved())

    class ConfigSaved(Message):
        """Posted when the config is saved."""
        pass
