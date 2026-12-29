"""Run after the pinned patches 01..09, common and X99 10, before make.
stock/ contains pristine GSP files copied from the verified NVIDIA archive.
Keep only the PCIe policy and X99 callback from the previous GSP changes.
"""
from pathlib import Path
import difflib
stock, src = Path("stock"), Path("src")
tu = Path("src/nvidia/src/kernel/gpu/gsp/arch/turing/kernel_gsp_tu102.c")
orig = (stock / tu).read_text()
patched = (src / tu).read_text()
def section(start, end):
    a = patched.index(start)
    return patched[a:patched.index(end, a)]
def insert(s, before, add):
    assert s.count(before) == 1, before
    return s.replace(before, add + before)
policy = section('static void\ns_cmp50ApplyGen2Policy','static NvU32\ns_cmp50StockflowGpuIndex')
regs = section('#define CMP50_PCIE_LINK_CAP ', 'void kgspCmp50Set')
early = section('        s_cmp50ApplyGen2Policy(pGpu, "post-booter");', '    }\n\n    // Send init RPCs')
helper = '''
/* EFI profile. Never modify FWSEC, Booter, signatures or FECS.
 * The pre-OS state is a hint for PCIe tuning only. It cannot certify SM count.
 * Require two independent speed readbacks and a plausible PCI capability
 * because an inaccessible MMIO aperture can also read as all ones.
 */
void nv_cmp50hx_early_gen2_retrain(void *nv);

#define CMP50_FECS_FEATURE_PLM        0x00409650U
#define CMP50_FECS_SPEED0             0x00409664U
#define CMP50_FECS_SPEED1             0x0040966CU
''' + regs + '''
static NvBool
s_cmp50EfiProfile(OBJGPU *pGpu)
{
    NvU32 plm, speed0, speed1, cap;
    NvBool match;

    if ((pGpu->idInfo.PCIDeviceID != 0x1E0910DEU) ||
        ((pGpu->idInfo.PCISubDeviceID != 0x155410DEU) &&
         (pGpu->idInfo.PCISubDeviceID != 0x371F1462U)))
        return NV_FALSE;

    plm = GPU_REG_RD32(pGpu, CMP50_FECS_FEATURE_PLM);
    speed0 = GPU_REG_RD32(pGpu, CMP50_FECS_SPEED0);
    speed1 = GPU_REG_RD32(pGpu, CMP50_FECS_SPEED1);
    cap = GPU_REG_RD32(pGpu, CMP50_PCIE_LINK_CAP);
    match = (plm == 0xFFFFFFFFU) && (speed0 == 0x88888888U) &&
            (speed1 == 8U) && (((cap & 0xFU) == 1U) || ((cap & 0xFU) == 2U));
    NV_PRINTF(LEVEL_ERROR,
              "CMP50_STOCKFLOW_EFI_V1: native_boot=1 preos_hint=%u "
              "FECS=%08x SS0=%08x SS1=%08x CAP=%08x\\n",
              (NvU32)match, plm, speed0, speed1, cap);
    return match;
}

''' + policy.rstrip() + '\n'
s = orig
s = s.replace('#include "lib/protobuf/prb.h"\n', '#include "lib/protobuf/prb.h"\n'+helper, 1)
s = insert(s, '\n    // Execute Scrubber if needed', '    NvBool cmp50Efi = NV_FALSE;\n')
s = insert(s, '        NV_ASSERT_OK_OR_RETURN(kflcnResetIntoRiscv_HAL(pGpu, pKernelFalcon));\n\n        // Load init args into mailbox regs',
           '        cmp50Efi = s_cmp50EfiProfile(pGpu);\n')
s = insert(s, '    // Send init RPCs necessary for GSP-RM booting, before creating OBJGPU.',
           '    if (cmp50Efi)\n    {\n' + early + '    }\n\n')
s = insert(s, '    NV_PRINTF(LEVEL_INFO, "GSP FW RM ready.\\n");', '''    if (cmp50Efi)
    {
        s_cmp50ApplyGen2Policy(pGpu, "gsp-ready");
        NV_PRINTF(LEVEL_ERROR,
                  "CMP50_GSP_READY_EFI_V1: CAP=%08x LC2=%08x SS0=%08x SS1=%08x\\n",
                  GPU_REG_RD32(pGpu, CMP50_PCIE_LINK_CAP),
                  GPU_REG_RD32(pGpu, CMP50_PCIE_LINK_CTRL2),
                  GPU_REG_RD32(pGpu, CMP50_FECS_SPEED0),
                  GPU_REG_RD32(pGpu, CMP50_FECS_SPEED1));
    }

''')
assert 'Exploit' not in s and 'kgspCmp50' not in s
assert s.count('nv_cmp50hx_early_gen2_retrain') == 2
assert s.count('s_cmp50ApplyGen2Policy') == 3
files = [p.relative_to(stock) for p in (stock/'src').rglob('*') if p.is_file()]
assert len(files) == 5 and tu in files
for path in files:
    (src/path).write_bytes(s.encode() if path == tu else (stock/path).read_bytes())
Path('01-efi-native-gen2.patch').write_text(''.join(difflib.unified_diff(
    orig.splitlines(True), s.splitlines(True), 'a/'+str(tu), 'b/'+str(tu))))
