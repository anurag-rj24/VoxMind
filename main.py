import argparse
import sys
from configs.settings import get_settings
from services.command_router import execute_command
from services.speech_service import SpeechService
from utils.init_schema import init_database


def run_cli_loop() -> None:
    print("\nVoxMind Interactive CLI Mode (type 'help' for commands, 'exit' to quit)")
    while True:
        try:
            user_input = input("\nYou > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nShutting down VoxMind.")
            break

        if not user_input:
            continue
        if user_input.lower() in {"exit", "quit", "bye"}:
            print("VoxMind > Goodbye.")
            break

        result = execute_command(user_input, source="cli", session_id="cli", launch_browser=True)
        print(f"VoxMind [{result['intent']}] > {result['response_text']}")
        for idx, art in enumerate(result["articles"], start=1):
            print(f"  {idx}. {art['title']} ({art['source']})")


def run_voice_loop(speech: SpeechService) -> None:
    settings = get_settings()
    caps = speech.capabilities()
    if not (caps["speech_recognition"] and caps["microphone"]):
        print("Microphone or SpeechRecognition backend unavailable. Switching to Interactive CLI Mode.")
        run_cli_loop()
        return

    speech.speak(f"Initializing {settings.app_name}.")
    print(f"Listening for wake words: {', '.join(settings.wake_words)} (Ctrl+C to exit)")

    while True:
        try:
            heard = speech.listen_once(timeout=3, phrase_time_limit=3)
            if not heard or heard.strip().lower() not in settings.wake_words:
                continue

            speech.speak("Yes, how can I help?")
            command = speech.listen_once(timeout=5, phrase_time_limit=7)
            if not command:
                speech.speak("I did not catch that.")
                continue

            print(f"Voice Command > {command}")
            if command.strip().lower() in {"exit", "stop", "shutdown", "quit"}:
                speech.speak("Shutting down VoxMind.")
                break

            result = execute_command(command, source="voice", session_id="voice", launch_browser=True)
            print(f"VoxMind [{result['intent']}] > {result['response_text']}")
            speech.speak(result["response_text"])
        except KeyboardInterrupt:
            print("\nShutting down VoxMind.")
            break
        except Exception as exc:
            print(f"Voice loop notice: {exc}")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="VoxMind Voice & CLI Automation Assistant")
    parser.add_argument("--mode", choices=["auto", "voice", "cli"], default="auto")
    parser.add_argument("--command", "-c", type=str, default="")
    args = parser.parse_args(argv)

    init_database()
    speech = SpeechService()

    if args.command:
        result = execute_command(args.command, source="cli", session_id="cli", launch_browser=False)
        print(f"[{result['intent']}] {result['response_text']}")
        return 0

    if args.mode == "cli":
        run_cli_loop()
    elif args.mode == "voice":
        run_voice_loop(speech)
    else:
        caps = speech.capabilities()
        if caps["speech_recognition"] and caps["microphone"]:
            run_voice_loop(speech)
        else:
            run_cli_loop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
