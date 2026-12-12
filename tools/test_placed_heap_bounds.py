from pathlib import Path
import re
import subprocess
import tempfile

source = Path(__file__).resolve().parents[1] / "plugin/nvmtl_vk.c"
placed_ok = re.search(r"^static int placed_ok\([^\n]+\n\{.*?^\}", source.read_text(), re.M | re.S).group()
test = r"""
#include <assert.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
typedef struct { uint64_t size, alignment; uint32_t memoryTypeBits; } VkMemoryRequirements;
typedef struct { size_t size; uint32_t memtype; } nvk_heap;
#define nvlog(...) ((void)0)
""" + placed_ok + r"""
int main(void)
{
    const nvk_heap heap = {4096, 1};
    VkMemoryRequirements req = {1024, 256, 1u << 1};
    assert(placed_ok(&req, &heap, 0, "buffer") == 0);
    assert(placed_ok(&req, &heap, 3072, "image") == 0);
    assert(placed_ok(&req, &heap, 3328, "image") != 0);
    assert(placed_ok(&req, &heap, 4096, "buffer") != 0);
    assert(placed_ok(&req, &heap, UINT64_MAX - 255, "buffer") != 0);
    assert(placed_ok(&req, &heap, 1, "buffer") != 0);
    req.memoryTypeBits = 1;
    assert(placed_ok(&req, &heap, 0, "image") != 0);
    puts("PASS: heap range, end boundary, offset overflow, alignment and memory type");
}
"""
with tempfile.TemporaryDirectory() as work:
    src = Path(work) / "test.c"
    src.write_text(test)
    exe = src.with_suffix("")
    subprocess.run(["cc", "-fsanitize=address,undefined", "-fno-sanitize-recover=all",
                    str(src), "-o", str(exe)], check=True)
    subprocess.run([exe], check=True)
