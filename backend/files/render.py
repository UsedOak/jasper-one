"""One render per isolated child. No application imports, paths or credentials."""
import ctypes as c
import io
import resource
import sys

from PIL import Image, ImageOps
import pypdfium2 as pdfium


def sandbox():
    Image.init()
    resource.setrlimit(resource.RLIMIT_CPU, (6, 7))
    resource.setrlimit(resource.RLIMIT_AS, (768 << 20, 768 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    lib = c.CDLL("libseccomp.so.2")
    lib.seccomp_init.restype = c.c_void_p
    ctx = c.c_void_p(lib.seccomp_init(0x00050001))  # EPERM unless explicitly allowed
    if not ctx:
        raise RuntimeError()
    for call in b"""read write close fstat lseek mmap mprotect munmap mremap brk madvise
                   futex getpid gettid getrandom clock_gettime gettimeofday sched_yield
                   rt_sigaction rt_sigprocmask rt_sigreturn sigaltstack exit exit_group""".split():
        nr = lib.seccomp_syscall_resolve_name(call)
        if nr < 0 or lib.seccomp_rule_add(ctx, 0x7fff0000, nr, 0):
            raise RuntimeError()
    if lib.seccomp_load(ctx):
        raise RuntimeError()


def render(data, kind, page, edge):
    if kind == "PDF":
        doc = pdfium.PdfDocument(data)
        pages = len(doc)
        if not 1 <= pages <= 200:
            raise ValueError()
        obj = doc[page]
        w, h = obj.get_size()
        if not (1 <= min(w, h) <= max(w, h) <= 20000):
            raise ValueError()
        image = obj.render(scale=edge / max(w, h)).to_pil()
    else:
        pages = 1
        image = Image.open(io.BytesIO(data), formats=[kind])
        if image.width * image.height > 50000000:
            raise ValueError()
        image.thumbnail((edge, edge))
        image = ImageOps.exif_transpose(image)
    rgba = image.convert("RGBA")
    canvas = Image.new("RGB", image.size, "white")
    canvas.paste(rgba, mask=rgba.getchannel("A"))
    output = io.BytesIO()
    canvas.save(output, format="JPEG", quality=88)
    sys.stdout.buffer.write(bytes([pages]) + output.getvalue())


if __name__ == "__main__":
    sandbox()
    render(sys.stdin.buffer.read(), sys.argv[1], int(sys.argv[2]), int(sys.argv[3]))
