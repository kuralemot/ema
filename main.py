"""EMA — Empathetic Messaging Assistant · entry point."""

import sys
import os

sys.path.insert(0, os.path.dirname(__file__))
from ui.chat_window import ChatWindow

def main():
    app = ChatWindow()
    app.mainloop()


if __name__ == "__main__":
    main()
