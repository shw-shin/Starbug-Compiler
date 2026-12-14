# compile.do: compile one cvw configuration once, with the same vlog/vopt options
# as cvw sim/questa/wally.do (no coverage, no lockstep, no GUI).
# Usage (from $WALLY/sim/questa):  vsim -c -do "do <path>/compile.do <config>"
# Result: library wkdir/<config>_xcheck with optimized design "testbenchopt".
onbreak {resume}
onerror {quit -f}

set CFG ${1}
set TESTBENCH testbench
set WKDIR wkdir/${CFG}_xcheck
set WALLY $::env(WALLY)
set CONFIG ${WALLY}/config
set SRC ${WALLY}/src
set TB ${WALLY}/testbench

if [file exists ${WKDIR}] {
    vdel -lib ${WKDIR} -all
}
vlib ${WKDIR}

# --- identical to wally.do ---
set INC_DIRS "+incdir+${CONFIG}/${CFG} +incdir+${CONFIG}/deriv/${CFG} +incdir+${CONFIG}/shared"
set SOURCES "${SRC}/cvw.sv ${TB}/${TESTBENCH}.sv ${TB}/common/*.sv ${SRC}/*/*.sv ${SRC}/*/*/*.sv ${WALLY}/addins/verilog-ethernet/*/*.sv ${WALLY}/addins/verilog-ethernet/*/*/*/*.sv"
vlog -permissive -lint -work ${WKDIR} {*}${INC_DIRS} {*}${SOURCES} -suppress 2282,2583,7053,7063,2596,13286,2605,2250
vopt ${WKDIR}.${TESTBENCH} -work ${WKDIR} -o testbenchopt
# -----------------------------

echo "XCHECK_COMPILE_DONE ${CFG}"
quit -f
