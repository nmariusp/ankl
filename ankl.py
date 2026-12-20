import argparse
import os
import shlex
import shutil
import subprocess
import sys
import threading
from typing import BinaryIO


class ToolRunner:
    """Tool runner."""

    def __init__(self, command: list[str]) -> None:
        """Init."""
        self.command = command
        self.lock = threading.Lock()
        self.command_line_written = False

    def write(self, target: BinaryIO, data: bytes) -> None:
        """Write."""
        with self.lock:
            if not self.command_line_written:
                sys.stdout.buffer.write((shlex.join(self.command) + "\n").encode("utf-8", errors="surrogateescape"))
                sys.stdout.buffer.flush()
                self.command_line_written = True
            target.write(data)
            target.flush()

    def forward(self, source: BinaryIO, target: BinaryIO) -> None:
        """Forward."""
        for line in iter(source.readline, b""):
            self.write(target, line)

    def run(self) -> int:
        """Run."""
        sys.stdout.flush()
        sys.stderr.flush()
        process = subprocess.Popen(self.command, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        threads = [
            threading.Thread(target=self.forward, args=(process.stdout, sys.stdout.buffer)),
            threading.Thread(target=self.forward, args=(process.stderr, sys.stderr.buffer)),
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        return process.wait()


def git_files(directory: str) -> list[str] | None:
    """Git files."""
    try:
        result = subprocess.run(
            ["git", "-C", directory, "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
            capture_output=True,
        )
    except FileNotFoundError:
        return None
    if result.returncode != 0:
        return None
    names = result.stdout.decode("utf-8", errors="surrogateescape").split("\0")
    return sorted(os.path.join(directory, name) for name in names if name)


def walked_files(directory: str) -> list[str]:
    """Walked files."""
    files = []
    for root, dirs, names in os.walk(directory):
        dirs[:] = sorted(dirs)
        files.extend(os.path.join(root, name) for name in sorted(names))
    return files


class Analyzer_Codespell:
    """Analyzer codespell."""

    DEB_PACKAGES = ["codespell"]
    EXTENSIONS = {
        ".c", ".cc", ".cpp", ".cxx", ".h", ".hh", ".hpp", ".hxx",
        ".m", ".mm", ".java", ".kt",
        ".qml", ".js", ".mjs", ".py", ".sh", ".pl", ".cmake",
        ".md", ".rst", ".docbook", ".entities", ".qdoc", ".dox", ".html", ".css", ".xsl",
        ".desktop", ".notifyrc", ".kcfg", ".kcfgc", ".ui", ".rc", ".qrc", ".xml",
        ".json", ".yml", ".yaml", ".toml", ".ini", ".conf",
    }
    NAMES = {"CMakeLists.txt", "README", "TODO", "INSTALL", "HACKING", "ChangeLog"}
    TEMPLATE_EXTENSION = ".in"
    SKIPPED_DIRS = {"po", "build"}
    TRANSLATION_DIRS = {
        "af", "am", "ar", "as", "ast", "az", "be", "be@latin", "bg", "bn", "bn_IN", "br", "bs", "ca", "ca@valencia",
        "crh", "cs", "csb", "cy", "da", "de", "el", "en_GB", "eo", "es", "et", "eu", "fa", "fi", "fr", "fy", "ga",
        "gd", "gl", "gu", "ha", "he", "hi", "hne", "hr", "hsb", "hu", "hy", "ia", "id", "ie", "is", "it", "ja", "ka",
        "kab", "kk", "km", "kn", "ko", "ku", "lb", "lg", "lo", "lt", "lv", "mai", "mk", "ml", "mr", "ms", "my",
        "nan_TW", "nan_TW@latin", "nb", "nds", "ne", "nl", "nn", "oc", "or", "pa", "pl", "ps", "pt", "pt_BR", "ro",
        "ru", "sa", "se", "si", "sk", "sl", "sq", "sr", "sr@ijekavian", "sr@ijekavianlatin", "sr@latin", "sv", "ta",
        "te", "tg", "th", "tok", "tr", "tt", "ug", "uk", "uz", "uz@cyrillic", "vi", "wa", "x-test", "xh", "zh_CN",
        "zh_HK", "zh_TW",
    }
    BATCH_SIZE = 500
    LANGUAGE = r"\[[a-z]{2,3}(?:_[A-Z]{2})?(?:@\w+)?\]|\[x-test\]"
    TRANSLATED_LINES = "|".join([
        rf"^\s*[\w-]+(?:{LANGUAGE})\s*=.*$",
        rf"\"[\w-]+(?:{LANGUAGE})\"\s*:\s*\"(?:[^\"\\]|\\.)*\"",
        r"<(\w+)[^>]*\bxml:lang=\"[^\"]*\"[^>]*>.*?</\1>",
    ])
    OPTIONS = [
        "--builtin", "clear,rare,en-GB_to_en-US",
        "--check-filenames",
        "--regex", r"[0-9]+[a-z]*|[A-Z]?[a-z]+(?:['’][a-z]+)*|[A-Z]+(?![a-z])",
        "--ignore-regex", TRANSLATED_LINES,
        "--ignore-words-list", "invokable,whats",
    ]

    def __init__(self) -> None:
        """Init."""
        self.translation_dir_cache: dict[str, bool] = {}

    def is_translation_dir(self, parent: str, name: str) -> bool:
        """Is translation dir."""
        if name not in self.TRANSLATION_DIRS:
            return False
        if parent not in self.translation_dir_cache:
            siblings = [d for d in os.listdir(parent) if d in self.TRANSLATION_DIRS and os.path.isdir(os.path.join(parent, d))]
            self.translation_dir_cache[parent] = len(siblings) >= 2
        return self.translation_dir_cache[parent]

    def is_checked(self, file: str, directory: str) -> bool:
        """Is checked."""
        *dirs, name = os.path.relpath(file, directory).split(os.sep)
        parent = directory
        for d in dirs:
            if d.startswith(".") or d in self.SKIPPED_DIRS or self.is_translation_dir(parent, d):
                return False
            parent = os.path.join(parent, d)
        if not self.is_checked_name(name):
            return False
        return os.path.isfile(file)

    def is_checked_name(self, name: str) -> bool:
        """Is checked name."""
        if name.endswith(self.TEMPLATE_EXTENSION):
            name = name.removesuffix(self.TEMPLATE_EXTENSION)
        return name in self.NAMES or os.path.splitext(name)[1].lower() in self.EXTENSIONS

    def files(self, path: str) -> list[str]:
        """Files."""
        if os.path.isfile(path):
            return [path]
        candidates = git_files(path)
        if candidates is None:
            candidates = walked_files(path)
        return [file for file in candidates if self.is_checked(file, path)]

    def run(self, path: str) -> int:
        """Run."""
        files = self.files(path)
        returncode = 0
        for start in range(0, len(files), self.BATCH_SIZE):
            batch = files[start:start + self.BATCH_SIZE]
            returncode = max(returncode, ToolRunner(["codespell", *self.OPTIONS, *batch]).run())
        return returncode


ANALYZERS = [Analyzer_Codespell()]


def deb_packages() -> list[str]:
    """Deb packages."""
    return [package for analyzer in ANALYZERS for package in analyzer.DEB_PACKAGES]


class ExecutorOfCommandLineArgument_Setup:
    """Executor of command line argument setup."""

    def command(self) -> str:
        """Command."""
        return "sudo apt install " + " ".join(deb_packages())

    def execute(self) -> int:
        """Execute."""
        print(self.command())
        return 0


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    """Parse args."""
    parser = argparse.ArgumentParser(prog="ankl", description="Analyzer for K - large")
    parser.add_argument("path", nargs="?", default=".", help="directory or file to analyze")
    parser.add_argument("--setup", action="store_true", help="print the command that installs the needed Ubuntu deb packages")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Main."""
    args = parse_args(argv)
    if args.setup:
        return ExecutorOfCommandLineArgument_Setup().execute()
    path = os.path.expanduser(args.path)
    if not os.path.exists(path):
        print(f"ankl: path not found: {path}", file=sys.stderr)
        return 2
    missing = [package for package in deb_packages() if shutil.which(package) is None]
    if missing:
        print(f"ankl: missing tools: {' '.join(missing)}. Run the command printed by: ankl --setup", file=sys.stderr)
        return 2
    return max(analyzer.run(path) for analyzer in ANALYZERS)


if __name__ == "__main__":
    sys.exit(main())
