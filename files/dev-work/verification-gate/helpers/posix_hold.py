"""The pre-effect barrier of an admitted POSIX gate stage (v0.8.2 Revision 47, A5-M; helpers/posix_stage.py).

``python -I -S -B posix_hold.py <fd> <token> -- <program> [args...]``. Started as the process an admitted stage or a
registered detachment will become, in its own session, it does nothing but read one byte from ``fd``: ``g`` after its
supervisor has durably recorded and acknowledged this exact process, and only then does it ``exec`` the program (the
pid and kernel start time stay the same across ``exec``). End of file -- the supervisor or the launcher is gone, or it
refused -- ends it at once with :data:`HELD_EXIT` and nothing run. ``token`` is not read: it names the reservation or
stage in the process's arguments for the record. Standard library only, and nothing else imported.
"""

import os
import sys

HELD_EXIT = 113

if __name__ == "__main__":
    try:
        fd = int(sys.argv[1])
        program = sys.argv[4:]
        if sys.argv[3] != "--" or not program:
            os._exit(HELD_EXIT)
        answer = os.read(fd, 1)
        os.close(fd)
    except (IndexError, ValueError, OSError):
        os._exit(HELD_EXIT)
    if answer != b"g":
        os._exit(HELD_EXIT)
    try:
        os.execvp(program[0], program)
    except OSError as exc:
        sys.stderr.write(f"posix_hold: cannot start {program[0]}: {exc}\n")
        sys.stderr.flush()
        os._exit(127)
