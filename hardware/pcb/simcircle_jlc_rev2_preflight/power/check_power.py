"""Read-only Rev 1 power-net checks and Rev 2 candidate calculations.
Print JSON to stdout. No CAD writes, hardware actions or network requests.
Units inside equations are V, A, ohm, s unless labelled. See README for limits.
"""
from pathlib import Path
import hashlib
import json
import math

PCB = Path(__file__).resolve().parents[2]
BASE = PCB / "simcircle_jlc_rev1"
ROOT = PCB.parents[1]


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def validate_source():
    digest = hashlib.sha256((BASE / "simcircle_jlc_rev1.kicad_pcb").read_bytes()).hexdigest()
    require(digest == "11023303943d5fde38ba463a6ef055ecb54f5f6834578beebf9ce03849100948", "Unexpected PCB revision")
    parts = {p["ref"]: p for p in json.loads((BASE / "design.json").read_text(encoding="utf-8"))["parts"]}
    expected = {
        "U3": ("C54313", "BAT_TS BAT_POS BAT_POS GND USB_EN2 USB_EN1 - GND - SYS_RAW SYS_RAW ILIM VBUS TMR - ISET GND"),
        "R13": ("C141682", "ISET GND"), "R14": ("C22994", "ILIM GND"),
        "R15": ("C852906", "TMR GND"), "R16": ("C25741", "USB_EN1 GND"),
        "R17": ("C25741", "USB_EN2 GND"), "R11": ("C23162", "3V3 IMU_SCL"),
        "R12": ("C23162", "3V3 IMU_SDA"), "C16": ("C59782", "VBUS GND"),
        "C17": ("C86038", "BAT_POS GND"), "C18": ("C86038", "SYS_RAW GND"),
        "Q1": ("C110499", "GATE SYS_RAW SYS_SW"), "R1": ("C21190", "SYS_RAW GATE"),
        "R4": ("C23179", "GATE Q2_COL"), "J1": (None, "BAT_POS CELL_N"),
        "J3": (None, "LCD_RST LCD_CS LCD_DC LCD_MOSI LCD_SCK GND SYS_SW"),
        "J4": (None, "BAT_TS GND"), "R31": ("C23206", "3V3 REG_FB"),
        "R32": ("C25804", "REG_FB GND"), "C20": ("C86038", "SYS_SW GND"),
        "C21": ("C86038", "SYS_SW GND"), "C22": ("C12891", "3V3 GND"),
        "C23": ("C12891", "3V3 GND"), "L1": ("C668312", "SW_L2 SW_L1"),
        "U4": ("C2845237", "SYS_SW GND GND REG_FB - 3V3 SW_L2 GND SW_L1 SYS_SW"),
        "U6": ("C183096", "- FET_COUT FET_DOUT CELL_N PROT_VDD PROT_VM"),
        "Q4": ("C187839", "FET_MID FET_MID FET_DOUT CELL_N FET_MID FET_MID CELL_N FET_MID"),
        "Q5": ("C187839", "FET_MID FET_MID FET_COUT SENSE_IN FET_MID FET_MID SENSE_IN FET_MID"),
        "R25": ("C2985715", "SENSE_IN SENSE_MID"), "R26": ("C2985715", "SENSE_MID GND"),
        "R19": ("C23138", "BAT_POS PROT_VDD"), "R20": ("C4190", "GND PROT_VM"),
    }
    for ref, (code, sequence) in expected.items():
        p = parts[ref]
        require(p.get("jlc_code") == code, f"{ref} part mismatch")
        nets = {str(k): (net if net != "-" else None) for k, net in enumerate(sequence.split(), 1)}
        require(p["pins"] == nets, f"{ref} pin mismatch")
    require(parts["R11"]["footprint"] == parts["R14"]["footprint"], "ILIM footprint mismatch")
    config = (ROOT / "shared" / "BoardConfig.h").read_text(encoding="utf-8")
    for setting in ["kChargerEn1 = 36", "kChargerEn2 = 37", "kChargerInputLimitMa = 100"]:
        require(setting in config, f"Recheck firmware {setting}")
    thermal = json.loads((BASE / "review/final_thermal_geometry_measurements.json").read_text())["U3"]
    require(thermal["holes"] == 4 and thermal["drill_diameters"] == [0.3], "Thermal geometry changed")
    return {"sha256": digest, "checked_manifest_parts": len(expected), "u3_paste_pct": thermal["paste_percentage"]}


def programming():
    # R values in kOhm and K in A*ohm give current in mA. Independent corners.
    def current(k, r, tol):
        return [k[0] / (r * (1 + tol)), k[1] / r, k[2] / (r * (1 - tol))]

    result = {}
    for temp in [0, 60]:  # magnitude of departure from 25 C, sensitivity screen
        tol = .01 + temp * 100e-6
        timer_tol = .001 + temp * 25e-6
        cc = current([797, 870, 975], 8.66, tol)
        timer = [71.5 * (1-timer_tol), 71.5, 71.5 * (1+timer_tol)]
        result[f"temperature_delta_{temp}C"] = {
            "CC_program_request_mA": cc,
            "precharge_program_request_mA": current([70, 88, 106], 8.66, tol),
            "USB100_termination_mA_when_enabled": [a*b for a,b in zip(cc, [.027,.033,.040])],
            "external_only_old_R14_screen_mA": current([1380,1530,1680], 3.24, tol),
            "external_only_new_R14_screen_mA": current([1380,1530,1680], 4.70, tol),
            "timer_resistance_kohm": timer,
            "unextended_fast_timer_hours": [10*r*k/3600 for r,k in zip(timer,[36,48,60])],
        }
        require(result[f"temperature_delta_{temp}C"]["external_only_new_R14_screen_mA"][2] < 500, "ILIM issue")
        require(18 < min(timer) and max(timer) < 72, "Timer out of range")
    result["USB100_shared_input_mA"] = [90,95,100]
    result["TS_hot_trip_kohm"] = [270/78,300/75,330/72]
    result["TS_cold_trip_kohm"] = [2000/78,2100/75,2200/72]
    result["3V3_PWM_V_reference_and_divider_only"] = [
        .495*(1+56*.99/(10*1.01)),3.3,.505*(1+56*1.01/(10*.99))]
    return result


def battery_case(v, rail_ma, lcd_ma, regulated, stress=False):
    # Loaded cell terminals, no USB. Lumped DC sensitivity model, not a design limit.
    # I = I_fixed + P_converter_in / (Vcell - I*Rseries).
    # Represent all fixed current at the end of the path for a conservative drop.
    r_sense = (.0303 + 2*.0116*1.4 + .0125) if stress else (.030 + 2*.0116 + .010)
    r_u3 = .175 if stress else .125
    r_q1 = .100 if stress else .062
    r_total = r_sense + r_u3 + r_q1
    eff = .80 if stress else .85
    fixed = .005 + (0 if regulated else lcd_ma/1000)
    power = 3.3 * (rail_ma + (lcd_ma if regulated else 0)) / (1000 * eff)
    disc = (v-r_total*fixed)**2 - 4*r_total*power
    require(disc > 0, "No DC operating solution for test load")
    amps = (v + r_total*fixed - math.sqrt(disc)) / (2*r_total)
    raw = v - amps*(r_sense + r_u3)
    vin = raw - amps*r_q1
    # Nominal 0.1 V Q2 VCE. R1/R4 typical. D1 is assumed off when button released.
    gate = (raw-.1) * 1000/(1000+470)
    duty = max(0,1-vin/3.3)
    coil = power/vin + vin*duty/(2*.376e-6*2.1e6) if duty else None
    return {"loaded_cell_V":v,"non_LCD_3V3_mA":rail_ma,"LCD_mA":lcd_ma,
            "lcd_supply":"3V3" if regulated else "SYS_SW","stress_assumptions":stress,
            "U3_battery_A":amps,"U3_drop_V":amps*r_u3, "U3_heat_W":amps**2*r_u3,
            "SYS_SW_V":vin,"Q1_Vgs_magnitude_V":gate,"Q1_below_1V8_test_point":gate<1.8,
            "U6_sensed_mV":1000*amps*r_sense,"boost_peak_A_estimate":coil,
            "U6_current_to_85mV_threshold_A":.085/r_sense-amps}


def load_budget():
    # Approximate USB budget at 4.4 V OUT, before DPPM, supplement or cable sag.
    usb = []
    for ma in [80,100,120,200]:
        need = 3.3*ma/(.85*4.4) + 5
        usb.append({"total_3V3_mA":ma, "system_at_4V4_mA":need,
                    "nominal_USB100_margin_before_supplement_mA":95-need})
    return {
        "illustrative_USB_charging_heat_W_5V_to_3V_at_95mA":(5-3)*.095,
        "theta_JA_reference_delta_C":44.5*(5-3)*.095,
        "USB100_regulated_LCD_break_even_3V3_mA":[(lim-5)*.85*4.4/3.3 for lim in (90,95,100)],
        "USB100_regulated_LCD_cases":usb,
        "battery_cases":[battery_case(v,a,b,reg,stress) for v,a,b,stress in [
            (3.7,120,80,False),(3.0,120,80,False),(2.8,120,80,False),
            (2.8,600,80,False),(2.8,600,80,True)] for reg in (False,True)],
        "protection_illustrative_trip_A":[.085/(.0303+.0116*2*1.4+.0125),
                                          .100/(.03+.0116*2+.01),
                                          .115/(.0297+.0091*2+.005)],
        "shunt_energy_at_40A_mJ_before_gate_turnoff":1000*40**2*.015*.000375,
    }


def latch_comparison():
    """A first-order screen. D1 reverse leakage and BJT process/temperature require testing."""
    results = []
    for raw in (2.50, 2.60, 2.65, 3.60, 4.50):
        for topology, r1, r4 in [("existing", 1000, 470), ("R4_330_trial", 1000, 330),
                                 ("dual_diode_option", 2200, 0)]:
            hold_current = (raw - .10) / (r1+r4)
            gate = .10 + hold_current*r4
            gate_low = raw*(r4*.99)/(1.01*r1+.99*r4)
            vgs_screen = (raw-.20)*(.99*r1)/(.99*r1+1.01*r4)
            results.append(dict(topology=topology, raw_V=raw, released_gate_V=gate,
                                held_Q1_Vgs_magnitude_V=raw-gate,
                                held_Q1_Vgs_1pct_Vce_0V20_screen_V=vgs_screen,
                                gate_low_1pct_ideal_Q2_V=gate_low,
                                D1_forward_at_Q3base_0V85_V=(.85-gate_low if r4 else None),
                                steady_Q2_collector_mA=hold_current*1000))
    return results


def rounded(obj):
    if isinstance(obj,dict):
        return {k:rounded(v) for k,v in obj.items()}
    if isinstance(obj,list):
        return [rounded(v) for v in obj]
    return round(obj,5) if isinstance(obj,float) else obj


if __name__ == "__main__":
    print(json.dumps(rounded({"scope":"Read-only design screen. No hardware measurements or release approval.",
                              "baseline":validate_source(), "candidate_U3_R14":["C528622","C23162"],
                              "programming_low_typ_high":programming(), "illustrations":load_budget(),
                              "latch_sensitivity":latch_comparison()}),indent=2))
