import os
from dotenv import load_dotenv


def main():
    load_dotenv()
    from fae_discovery.tui.textual_app import run as run_textual

    run_textual()


if __name__ == "__main__":
    main()

