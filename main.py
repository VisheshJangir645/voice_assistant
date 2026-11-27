import sys
from core.assistant_engine import AssistantEngine


def main():
    try:
        app = AssistantEngine()
        app.run()
    except KeyboardInterrupt:
        print("\nStopping...")
        sys.exit(0)
    except Exception as e:
        print(f"Critical Error: {e}")


if __name__ == "__main__":
    main()
