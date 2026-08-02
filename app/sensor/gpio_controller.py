"""
VigilNetra Raspberry Pi GPIO Interface.
Controls physical emergency panic buttons, status LEDs, and warning buzzers.
"""

import time
import threading
import logging
from typing import Callable, Optional
from app.config.settings import settings

logger = logging.getLogger("VigilNetra.GPIO")


class GPIOController:
    def __init__(self):
        self.panic_pin = settings.PANIC_BUTTON_GPIO_PIN
        self.buzzer_pin = settings.BUZZER_GPIO_PIN
        self.is_rpi = False
        self.on_panic_callback: Optional[Callable[[], None]] = None
        self._init_gpio()

    def _init_gpio(self):
        """Initializes RPi.GPIO library if running on Raspberry Pi hardware."""
        try:
            import RPi.GPIO as GPIO
            GPIO.setmode(GPIO.BCM)
            GPIO.setup(self.panic_pin, GPIO.IN, pull_up_down=GPIO.PUD_UP)
            GPIO.setup(self.buzzer_pin, GPIO.OUT)
            
            # Setup interrupt for physical SOS button
            GPIO.add_event_detect(self.panic_pin, GPIO.FALLING, 
                                  callback=self._handle_panic_interrupt, bouncetime=500)
            self.is_rpi = True
        except Exception:
            self.is_rpi = False

    def register_panic_callback(self, callback: Callable[[], None]):
        """Registers a function callback to be invoked when SOS button is pressed."""
        self.on_panic_callback = callback

    def _handle_panic_interrupt(self, channel):
        """GPIO interrupt handler for physical SOS button."""
        if self.on_panic_callback:
            self.on_panic_callback()

    def trigger_buzzer(self, duration_sec: float = 1.0, pulses: int = 3):
        """Fires warning buzzer pulses."""
        def _beep():
            if self.is_rpi:
                import RPi.GPIO as GPIO
                for _ in range(pulses):
                    GPIO.output(self.buzzer_pin, GPIO.HIGH)
                    time.sleep(duration_sec / pulses)
                    GPIO.output(self.buzzer_pin, GPIO.LOW)
                    time.sleep(0.1)

        threading.Thread(target=_beep, daemon=True).start()

    def cleanup(self):
        """Releases GPIO pins."""
        if self.is_rpi:
            try:
                import RPi.GPIO as GPIO
                GPIO.cleanup()
            except Exception as e:
                logger.debug(f"GPIO cleanup exception ({e}).")
