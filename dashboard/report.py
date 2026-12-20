"""The small report behind every prediction: what was decided, why, and what to do next."""
import pandas as pd

from dashboard.ui import LABEL, amount, name_of
from src.config import BENIGN

ADVICE = {
    "Denial of service": ("The target is being flooded or kept busy so that real users cannot reach it.",
                          ["Limit the rate of traffic from the source or block it upstream.", "Check that the target service still answers.",
                           "Look for other sources doing the same (distributed attack)."]),
    "Reconnaissance": ("Somebody is looking for open doors: machines, ports or services to attack later.",
                       ["Check which ports answered the source.", "Block the source if it is not an approved scanner.",
                        "Watch the probed machines for a follow-up attack."]),
    "Credential attacks": ("Somebody is trying many passwords on a login service.",
                           ["Check for a successful login after the failures.", "Lock or rate-limit the account and the source.",
                            "Turn on multi-factor authentication for the service."]),
    "Web and injection": ("A web application is receiving input meant to make it run commands or leak data.",
                          ["Read the web server logs at this time.", "Check the application and database for changes.",
                           "Add or tighten web application firewall rules."]),
    "Malware and botnets": ("A device behaves as if it were infected and controlled from outside.",
                            ["Isolate the device from the network.", "Look for other devices talking to the same address.", "Scan or re-image the device."]),
    "Exploitation and intrusion": ("Somebody is trying to use a software weakness to get into a machine.",
                                   ["Check that the target is patched.", "Look for new processes or accounts on it.", "Keep the logs for the investigation."]),
    "Interception and spoofing": ("Somebody pretends to be another machine to read or change traffic.",
                                  ["Check the ARP and DNS tables of the affected machines.", "Find the device that answers in place of the real one.",
                                   "Renew passwords that crossed the network unencrypted."]),
    "Fuzzing and crypto": ("A service is receiving malformed or random input to make it fail.",
                           ["Check the service for crashes or errors.", "Block the source.", "Update the service."]),
    "Data theft": ("Data may be leaving the network.", ["Find out which data left and where it went.", "Cut the connection to the destination.",
                                                     "Start the data-breach procedure."]),
    BENIGN: ("The traffic looks like normal use.", ["No action needed."]),
}


def evidence(det, x, n=5):
    """The n features that weighed most on attack / benign: value, usual values, push."""
    base, c = det.explain(x, "is_attack", "Attack")
    units, typ = det.in_units(x), det.meta["typical"]
    rows = []
    for f, push in c.head(n).items():
        unit = LABEL.get(f, (f, ""))[1]
        low, high, share = typ[BENIGN][f][1], typ[BENIGN][f][3], typ[BENIGN][f][5]
        usual = f"{100 * share:.0f} % of normal traffic" if unit == "yes" else (
            amount(low, unit) if amount(low, unit) == amount(high, unit) else f"{amount(low, unit)} to {amount(high, unit)}")
        rows.append({"feature": f, "Clue": name_of(f), "This traffic": amount(units[f], unit), "Normal traffic": usual,
                     "push": push, "unit": unit})
    return base, c, pd.DataFrame(rows)


def sentences(ev):
    out = []
    for r in ev.itertuples():
        way = "towards **attack**" if r.push > 0 else "towards **normal**"
        seen = r._4  # Normal traffic
        usual = f"true for {seen}" if r.unit == "yes" else f"normal traffic is usually {seen}"
        out.append(f"**{r.Clue}: {r._3}** ({usual}). This moves the decision {way} by {abs(100 * r.push):.0f} points.")
    return out


def text_report(source, row, threshold, base, ev, truth=None):
    fam = row["family"]
    about, steps = ADVICE[fam]
    verdict = f"ATTACK - {fam}" if row["alert"] else "NORMAL TRAFFIC"
    lines = ["# Detection report", "", f"- **Detector:** {source}", f"- **Decision:** {verdict}",
             f"- **Attack probability:** {100 * row['attack probability']:.1f} % (alert from {100 * threshold:.0f} %)"]
    if row["alert"]:
        lines.append(f"- **Confidence in the attack type:** {100 * row['family confidence']:.0f} %")
    if truth:
        lines.append(f"- **True label in the dataset:** {truth}")
    lines += ["", "## Why", "", f"Before looking at the traffic the model starts from {100 * base:.0f} %. The clues that moved it most:", ""]
    lines += [f"{i}. {s}" for i, s in enumerate(sentences(ev), 1)]
    lines += ["", "## What it means", "", about, "", "## What to do", ""] + [f"- {s}" for s in steps]
    return "\n".join(lines)
