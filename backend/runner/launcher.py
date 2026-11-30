"""Trusted pre-exec helper. It drops privileges before replacing itself with user code."""
import ctypes
import errno
import os
import platform
import resource
import sys


class SockFilter(ctypes.Structure):
    _fields_ = [("code", ctypes.c_ushort), ("jt", ctypes.c_ubyte),
                ("jf", ctypes.c_ubyte), ("k", ctypes.c_uint)]


class SockFprog(ctypes.Structure):
    _fields_ = [("length", ctypes.c_ushort), ("filters", ctypes.POINTER(SockFilter))]


def _install_no_network_filter() -> None:
    """Deny socket syscalls in the untrusted process, even though its parent has a TCP interface."""
    machine = platform.machine().lower()
    x86_64_syscalls = {41, 42, 43, 44, 45, 46, 47, 48, 49, 50, 53, 288, 299, 307, 425, 426, 427}
    arm64_syscalls = {198, 199, 200, 201, 202, 203, 206, 207, 210, 211, 212, 242, 243, 269, 425, 426, 427}
    if machine in {"x86_64", "amd64"}:
        audit_arch, denied_syscalls = 0xC000003E, x86_64_syscalls
    elif machine in {"aarch64", "arm64"}:
        audit_arch, denied_syscalls = 0xC00000B7, arm64_syscalls
    else:
        raise RuntimeError("Unsupported architecture for the Python no-network filter.")
    # BPF: require the expected syscall ABI, then return EPERM for networking and io_uring calls.
    instructions = [
        SockFilter(0x20, 0, 0, 4),  # BPF_LD | BPF_W | BPF_ABS: seccomp_data.arch
        SockFilter(0x15, 1, 0, audit_arch),  # BPF_JMP | BPF_JEQ | BPF_K
        SockFilter(0x06, 0, 0, 0x80000000),  # BPF_RET | SECCOMP_RET_KILL_PROCESS
        SockFilter(0x20, 0, 0, 0),  # seccomp_data.nr
    ]
    deny_target = 4 + len(denied_syscalls) + 1
    for syscall_number in sorted(denied_syscalls):
        jump = deny_target - (len(instructions) + 1)
        instructions.append(SockFilter(0x15, jump, 0, syscall_number))
    instructions.extend([
        SockFilter(0x06, 0, 0, 0x7FFF0000),  # SECCOMP_RET_ALLOW
        SockFilter(0x06, 0, 0, 0x00050000 | errno.EPERM),  # SECCOMP_RET_ERRNO | EPERM
    ])
    filters = (SockFilter * len(instructions))(*instructions)
    program = SockFprog(len(instructions), filters)
    libc = ctypes.CDLL(None, use_errno=True)
    libc.prctl.argtypes = [ctypes.c_int, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong]
    libc.prctl.restype = ctypes.c_int
    if libc.prctl(38, 1, 0, 0, 0) != 0:  # PR_SET_NO_NEW_PRIVS
        raise OSError(ctypes.get_errno(), "Could not enable no_new_privs for execution.")
    if libc.prctl(22, 2, ctypes.addressof(program), 0, 0) != 0:  # PR_SET_SECCOMP, SECCOMP_MODE_FILTER
        raise OSError(ctypes.get_errno(), "Could not install the no-network seccomp filter.")


def main() -> None:
    script, uid_text, workdir = sys.argv[1:4]
    uid = int(uid_text)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (3, 3))
    resource.setrlimit(resource.RLIMIT_AS, (256 * 1024 * 1024, 256 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_FSIZE, (5 * 1024 * 1024, 5 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_NOFILE, (24, 24))
    resource.setrlimit(resource.RLIMIT_NPROC, (16, 16))
    resource.setrlimit(resource.RLIMIT_STACK, (16 * 1024 * 1024, 16 * 1024 * 1024))
    _install_no_network_filter()
    os.setgroups([])
    os.setgid(uid)
    os.setuid(uid)
    os.chdir(workdir)
    safe_env = {
        "PATH": "/usr/local/bin:/usr/bin:/bin",
        "HOME": workdir,
        "TMPDIR": workdir,
        "PYTHONIOENCODING": "utf-8",
    }
    os.execve(sys.executable, [sys.executable, "-I", "-S", script], safe_env)


if __name__ == "__main__":
    main()
