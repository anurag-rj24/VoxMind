import importlib.util
import os
import tempfile
from configs.settings import get_settings


def _has_module(module_name: str) -> bool:
    return importlib.util.find_spec(module_name) is not None


class SpeechService:
    def __init__(self, tts_engine: str | None = None):
        self.tts_engine = (tts_engine or get_settings().tts_engine or "gtts").lower()
        self._pyttsx_engine = None
        self._mixer_ready = False

    def capabilities(self) -> dict[str, bool]:
        has_sr = _has_module("speech_recognition")
        has_mic = False
        if has_sr:
            try:
                import speech_recognition as sr

                sr.Microphone.list_microphone_names()
                has_mic = True
            except Exception:
                has_mic = False

        return {
            "speech_recognition": has_sr,
            "microphone": has_mic,
            "gtts": _has_module("gtts"),
            "pygame": _has_module("pygame"),
            "pyttsx3": _has_module("pyttsx3"),
        }

    def speak(self, text: str) -> str:
        if not text:
            return "SILENT"
        if self.tts_engine == "gtts" and self._speak_gtts(text):
            return "GTTS"
        if self._speak_pyttsx3(text):
            return "PYTTSX3"
        print(f"[VoxMind]: {text}")
        return "CONSOLE"

    def _speak_gtts(self, text: str) -> bool:
        temp_path = None
        try:
            from gtts import gTTS
            import pygame

            if not self._mixer_ready:
                pygame.mixer.init()
                self._mixer_ready = True

            with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tmp:
                temp_path = tmp.name

            gTTS(text=text, lang="en").save(temp_path)
            pygame.mixer.music.load(temp_path)
            pygame.mixer.music.play()
            clock = pygame.time.Clock()
            while pygame.mixer.music.get_busy():
                clock.tick(10)
            pygame.mixer.music.unload()
            return True
        except Exception:
            return False
        finally:
            if temp_path and os.path.exists(temp_path):
                try:
                    os.remove(temp_path)
                except OSError:
                    pass

    def _speak_pyttsx3(self, text: str) -> bool:
        try:
            import pyttsx3

            if self._pyttsx_engine is None:
                self._pyttsx_engine = pyttsx3.init()
            self._pyttsx_engine.say(text)
            self._pyttsx_engine.runAndWait()
            return True
        except Exception:
            return False

    def listen_once(self, timeout: int = 4, phrase_time_limit: int = 6) -> str | None:
        try:
            import speech_recognition as sr

            recognizer = sr.Recognizer()
            with sr.Microphone() as source:
                recognizer.adjust_for_ambient_noise(source, duration=0.3)
                audio = recognizer.listen(source, timeout=timeout, phrase_time_limit=phrase_time_limit)
            return recognizer.recognize_google(audio)
        except Exception:
            return None
