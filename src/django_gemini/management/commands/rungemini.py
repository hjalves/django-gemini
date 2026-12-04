"""Development server: serve the project over Gemini with asgi-gemini.

Works like ``runserver``: it runs the system checks, warns about unapplied
migrations and restarts when Python files change.

    python manage.py rungemini              # gemini://localhost/ on 127.0.0.1:1965
    python manage.py rungemini 1966
    python manage.py rungemini 0.0.0.0:1965 --hostname example.org

It serves settings.ASGI_APPLICATION (wrapped in a GeminiBridge if it isn't
one), or, without that setting, django_gemini.asgi.get_asgi_application().
"""

import sys
from datetime import datetime

import django
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.http.request import validate_host
from django.utils import autoreload
from django.utils.module_loading import import_string


def get_application():
    from django_gemini.asgi import GeminiBridge, get_asgi_application

    path = getattr(settings, "ASGI_APPLICATION", None)
    if not path:
        return get_asgi_application()
    try:
        application = import_string(path)
    except (AttributeError, ImportError) as e:
        raise CommandError(f"Could not import ASGI_APPLICATION {path!r}: {e}") from e
    return (
        application
        if isinstance(application, GeminiBridge)
        else GeminiBridge(application)
    )


class Command(BaseCommand):
    help = "Starts a Gemini development server for this project, using asgi-gemini."

    # Checks run in inner_run, so they're repeated after each reload.
    requires_system_checks = []

    default_addr = "127.0.0.1"
    default_port = 1965

    def add_arguments(self, parser):
        parser.add_argument(
            "addrport", nargs="?", help="Optional port number, or ipaddr:port"
        )
        parser.add_argument(
            "--hostname",
            default="localhost",
            help="Server hostname, used for the ad-hoc TLS certificate (default: localhost)",
        )
        parser.add_argument("--certfile", help="TLS certificate file (default: ad-hoc)")
        parser.add_argument("--keyfile", help="TLS private key file")
        parser.add_argument(
            "--noreload",
            action="store_false",
            dest="use_reloader",
            help="Don't restart the server when code changes",
        )
        parser.add_argument(
            "--skip-checks", action="store_true", help="Skip system checks"
        )

    def handle(self, *args, **options):
        options["addr"], options["port"] = self.parse_addrport(options["addrport"])
        if options["keyfile"] and not options["certfile"]:
            raise CommandError("--keyfile needs --certfile")
        if options["use_reloader"]:
            autoreload.run_with_reloader(self.inner_run, **options)
        else:
            self.inner_run(**options)

    def parse_addrport(self, addrport):
        if not addrport:
            return self.default_addr, self.default_port
        addr, _, port = addrport.rpartition(":")
        if not port.isdigit():
            raise CommandError(
                f"{addrport!r} is not a valid port number or address:port pair."
            )
        return addr.strip("[]") or self.default_addr, int(port)

    def inner_run(self, **options):
        # If importing code raised, show it here so the reloader keeps watching.
        autoreload.raise_last_exception()

        if not options["skip_checks"]:
            self.stdout.write("Performing system checks...\n\n")
            self.check(display_num_errors=True)
        self.check_migrations()

        application = get_application()

        hostname, port = options["hostname"], options["port"]
        if not validate_host(hostname, settings.ALLOWED_HOSTS):
            self.stderr.write(
                self.style.WARNING(
                    f"{hostname!r} is not in ALLOWED_HOSTS, so requests for it will "
                    "get a 59 (bad request) response."
                )
            )

        url = f"gemini://{hostname}{'' if port == 1965 else f':{port}'}/"
        quit_command = "CTRL-BREAK" if sys.platform == "win32" else "CONTROL-C"
        self.stdout.write(
            f"{datetime.now().strftime('%B %d, %Y - %X')}\n"
            f"Django version {django.get_version()}, using settings {settings.SETTINGS_MODULE!r}\n"
            f"Starting Gemini development server at {url} "
            f"(listening on {options['addr']}:{port})\n"
            f"Quit the server with {quit_command}.\n"
        )

        # Imported here: asgi_gemini installs Twisted's asyncio reactor on import.
        from asgi_gemini import run

        run(
            application,
            host=options["addr"],
            port=port,
            hostname=hostname,
            certfile=options["certfile"],
            keyfile=options["keyfile"],
            # The reloader runs us in a background thread, where Python doesn't
            # allow signal handlers; the reloader handles CONTROL-C.
            install_signal_handlers=not options["use_reloader"],
        )
