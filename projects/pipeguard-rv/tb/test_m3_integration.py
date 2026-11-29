"""Integration, lock-step false-positive, and branch-intent fault tests for M3."""
import cocotb
from cocotb.handle import Force, Release
from cocotb.triggers import Timer

from programs import directed, random_program
from test_b0_equivalence import (
    check_arch_state,
    check_cycle,
    check_events,
    load_and_reset,
    tick,
)

FC_REDIRECT_TARGET = 4
FC_REDIRECT_SPURIOUS = 5


async def run_m3_lockstep(dut, prog):
    await load_and_reset(dut, prog.words)
    events = {"redirect": 0, "stall": 0, "align": 0}
    check_cycle(dut, 0, prog.name, events)
    for cyc in range(1, prog.cycles + 1):
        await tick(dut)
        check_cycle(dut, cyc, prog.name, events)
    check_arch_state(dut, prog)
    check_events(prog, events)


@cocotb.test()
async def test_m3_directed_lockstep_zero_fp(dut):
    """All 15 directed programs pass lock-step with 0 false positives in M3."""
    for prog in directed():
        dut._log.info(f"M3 directed lockstep: {prog.name}")
        await run_m3_lockstep(dut, prog)


@cocotb.test()
async def test_m3_random_lockstep_zero_fp(dut):
    """All 10 random RV32I programs pass lock-step with 0 false positives in M3."""
    for seed in range(10):
        prog = random_program(seed=seed, length=48)
        dut._log.info(f"M3 random lockstep: {prog.name}")
        await run_m3_lockstep(dut, prog)


@cocotb.test()
async def test_m3_catches_branch_taken_flip(dut):
    """M3 catches EX-stage branch_taken flip (which M1/M2 missed)."""
    prog = directed()[0]
    await load_and_reset(dut, prog.words)
    for _ in range(3):
        await tick(dut)

    bt = dut.dut_cpu.u_core.branch_taken
    bt.value = Force(1)
    await Timer(1, unit="ns")

    assert int(dut.dut_fault_detected.value) == 1
    await tick(dut)
    assert int(dut.dut_fault_sticky.value) == 1
    assert int(dut.dut_fault_class.value) == FC_REDIRECT_SPURIOUS
    bt.value = Release()


@cocotb.test()
async def test_m3_catches_branch_target_corruption(dut):
    """M3 catches EX-stage branch_target corruption on a taken branch."""
    prog = [p for p in directed() if p.name == "branch_taken_forward"][0]
    await load_and_reset(dut, prog.words)

    bt = dut.dut_cpu.u_core.branch_taken
    btgt = dut.dut_cpu.u_core.branch_target
    caught = False
    for _ in range(20):
        await Timer(1, unit="ns")
        if int(bt.value) == 1:
            orig = int(btgt.value)
            btgt.value = Force(orig ^ 0x4)
            await Timer(1, unit="ns")
            assert int(dut.dut_fault_detected.value) == 1
            await tick(dut)
            assert int(dut.dut_fault_sticky.value) == 1
            assert int(dut.dut_fault_class.value) == FC_REDIRECT_TARGET
            btgt.value = Release()
            caught = True
            break
        await tick(dut)
    assert caught, "branch_taken_forward did not assert branch_taken"
