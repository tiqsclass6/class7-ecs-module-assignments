"""Drop to the unprivileged runner after making the task volume writable."""
import os
import sys


def main() -> None:
    if os.geteuid() == 0:
        os.makedirs("/tmp", exist_ok=True)
        os.chown("/tmp", 10001, 10001)
        os.chmod("/tmp", 0o1777)
        os.setgid(10001)
        os.setuid(10001)
    os.execvp(sys.argv[1], sys.argv[1:])


if __name__ == "__main__":
    main()
