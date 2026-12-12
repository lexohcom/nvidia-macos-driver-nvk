from pathlib import Path
import re
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
source = (root / "plugin/nvmtl_vk.c").read_text()
def implementation(name):
    return re.search(rf"^[^\n]+\b{name}\([^\n]+\n\{{.*?^\}}",
                     source, re.S | re.M).group()

harness = r"""
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
typedef uint64_t VkDeviceSize;
typedef struct { void *mem; } nvk_heap;
static int alloc_failure, clear_failure, device_lost, cleared, released;
static int nvmtl_vk_heap_create(size_t size, int shared, nvk_heap *heap)
{
    (void)size; (void)shared;
    heap->mem = alloc_failure ? NULL : heap;
    return alloc_failure;
}
static int nvmtl_vk_heap_zero(nvk_heap *heap, const char *what)
{
    (void)what;
    assert(heap->mem);
    cleared++;
    return clear_failure;
}
static void nvmtl_vk_heap_destroy(nvk_heap *heap)
{
    if (device_lost) return;
    released++;
    heap->mem = NULL;
}
""" + implementation("nvmtl_heap_fill_size") + implementation("nvmtl_vk_heap_create_zeroed") + r"""
int main(void)
{
    nvk_heap heap;
    assert(nvmtl_heap_fill_size(1) == 4);
    assert(nvmtl_heap_fill_size(4096) == 4096);
    assert(nvmtl_heap_fill_size(4097) == 4100);
    alloc_failure = 1;
    assert(nvmtl_vk_heap_create_zeroed(4097, 0, &heap, "placement") && !heap.mem);
    assert(cleared == 0 && released == 0);
    alloc_failure = 0;
    clear_failure = 1;
    assert(nvmtl_vk_heap_create_zeroed(4097, 0, &heap, "automatic") && !heap.mem);
    assert(cleared == 1 && released == 1);
    device_lost = 1;
    assert(nvmtl_vk_heap_create_zeroed(4097, 0, &heap, "lazy") && !heap.mem);
    assert(cleared == 2 && released == 1);
    device_lost = 0;
    clear_failure = 0;
    assert(!nvmtl_vk_heap_create_zeroed(4097, 1, &heap, "placement") && heap.mem);
    assert(cleared == 3 && released == 1);
    puts("PASS: clear before use, failures keep backing unpublished, aligned fill extent");
}
"""

with tempfile.TemporaryDirectory() as work:
    src = Path(work) / "test.c"
    src.write_text(harness)
    exe = src.with_suffix("")
    subprocess.run(["cc", "-fsanitize=address,undefined", "-fno-sanitize-recover=all",
                    str(src), "-o", str(exe)], check=True)
    subprocess.run([exe], check=True)
