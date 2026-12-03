"""Prepare real-world (CC BY 4.0 OSF) and clearly labeled synthetic ML datasets.

Outputs:
  - machine_learning/datasets/realworld_energy_reviews_cleaned.csv
  - machine_learning/datasets/synthetic_energy_feedback.csv
"""
from __future__ import annotations

import csv
import re
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
RAW_OSF_XLSX = BASE_DIR / "raw" / "household_energy_app_reviews.xlsx"
OUT_REALWORLD_CSV = BASE_DIR / "realworld_energy_reviews_cleaned.csv"
OUT_SYNTHETIC_CSV = BASE_DIR / "synthetic_energy_feedback.csv"

SPAM_PATTERNS = re.compile(
    r"(use (the |my )?code|referral|bonus code|get \d+\s*kr|shop for in tibber|invite code)",
    re.IGNORECASE,
)

# Distinct phrasing groups per (issue_category, sentiment) to allow group-disjoint splits
# without template leakage. None of the unseen Task 6 evaluation sentences are included.
SYNTHETIC_PHRASINGS: dict[str, dict[str, list[str]]] = {
    "power interruption": {
        "negative": [
            "Unexpected blackout hit our neighborhood for {dur} without any restoration estimate.",
            "Feeder line keeps tripping every evening after sunset, disrupting work and study.",
            "Power supply has failed repeatedly since morning and nobody updated the outage tracker.",
            "Sudden outage after a mild drizzle left the entire block without electricity overnight.",
            "Unannounced load shedding returned for {dur} today despite normal grid demand.",
            "Substation breaker tripped twice before noon and appliances shut down abruptly.",
            "No power at home for {dur}; backup inverter batteries are completely drained.",
            "Overhead conductor snapped near the main road and power remains disconnected.",
            "Chronic afternoon power cuts are halting small clinics and water pumps locally.",
            "Outage restoration took nearly {dur} with zero SMS communication to consumers.",
            "The electricity supply was not restored on time after the feeder breakdown.",
            "Repeated blackouts across our sector have made daily work impossible this week.",
            "Power went down three times before lunch and came back without stable load.",
            "Unplanned outage left our apartment complex in darkness for {dur} tonight.",
            "Grid trip cut off electricity to the entire market lane during peak evening hours.",
            "Power was not available for {dur} because the local fuse blew again.",
            "Blackout hit right after evening switching and customer alerts never arrived.",
            "Ongoing outages every second day have made electricity supply totally undependable.",
        ],
        "positive": [
            "Power stayed completely uninterrupted throughout the storm and heavy wind last night.",
            "Line crew isolated the cable fault and restored electricity within {mins} minutes.",
            "Advance outage alert arrived a day early and supply returned ahead of schedule.",
            "Grid reliability has improved noticeably this quarter with zero unplanned blackouts.",
            "Emergency repair team replaced the blown pole fuse quickly and restored power fast.",
            "No interruptions occurred during peak evening cooling demand all month.",
            "Automatic feeder switching kept downtime under two minutes during maintenance.",
            "Dependable round-the-clock power supply eliminated our reliance on diesel backup.",
            "Prompt fault clearance prevented a prolonged blackout in our residential block.",
            "Transformer changeover happened smoothly and electricity remained steady all week.",
            "No blackouts or unscheduled feeder shutdowns happened anywhere in our ward this month.",
            "Restoration crew worked through rain and brought power back in under {mins} minutes.",
            "Continuous electricity availability without sudden trips made working from home easy.",
            "Reliability on our suburban feeder has never been better than this season.",
        ],
        "neutral": [
            "Received a utility SMS noting a planned {dur} maintenance shutdown this Sunday.",
            "Supply switched over to the backup feeder for roughly sixty seconds this morning.",
            "Outage portal lists scheduled pole replacement work between ten and one today.",
            "Feeder inspection is underway in our zone with an expected completion at noon.",
            "Checking the estimated restoration window for the planned transformer maintenance.",
            "Brief changeover flicker occurred around eight o'clock during substation testing.",
            "Utility bulletin announced routine tree-clearing outage slots for next Tuesday.",
            "Notification states power will temporarily turn off for cable jointing tomorrow.",
            "Substation maintenance notice mentions a two-hour planned shutdown next weekend.",
            "Outage status map currently shows routine feeder switching in sector four.",
            "Scheduled transformer oil filtration will pause supply briefly on Thursday morning.",
            "Power blinked once during grid synchronization around noon.",
        ],
    },
    "billing": {
        "negative": [
            "Monthly electricity invoice doubled suddenly even though meter readings stayed flat.",
            "Printed units on the bill do not match the digital display on our smart meter.",
            "Payment was deducted twice via UPI while the consumer portal still flags overdue.",
            "Received estimated average bills for three straight months instead of actual reads.",
            "Late penalty was tacked onto my statement even though payment cleared before due date.",
            "Smart meter billing portal generated a bogus arrears line that remains unresolved.",
            "Billing cycle stretched to forty-eight days, pushing consumption into the top slab.",
            "Invoice PDF omits itemized fixed charges and fuel adjustment calculations.",
            "Billing dispute filed two weeks ago has not received a revised statement yet.",
            "Incorrect disconnection warning arrived despite zero pending balance on the account.",
            "Auto-debit failed silently and triggered an unfair reconnection charge on the bill.",
            "Net-metering credit did not appear on this month's electricity statement.",
            "Bill amount is not accurate because the meter reader never checked our digital dial.",
            "Wrong previous-reading carryover inflated our current billing statement sharply.",
            "Duplicate service tax line appeared on the invoice and portal offers no correction button.",
            "Account statement still shows unpaid arrears that we cleared at the counter last month.",
            "Estimated billing keeps overcharging closed apartments with zero real consumption.",
            "No breakdown of demand charges was included in the revised invoice email.",
        ],
        "positive": [
            "Smart meter billing matches my daily usage logs down to the exact kilowatt-hour.",
            "Online bill payment and instant PDF receipt generation worked effortlessly today.",
            "Billing error on our commercial meter was corrected within two working days.",
            "New invoice layout clearly breaks down slab charges, fixed fees, and taxes.",
            "Timely due-date reminders and zero-fee portal payments make billing stress-free.",
            "Solar export units were accurately credited on this month's utility statement.",
            "Paperless monthly statements arrive reliably on the first of every billing cycle.",
            "Excess security deposit adjustment showed up automatically as a bill credit.",
            "Automated meter reading ended all estimated-bill surprises in our building.",
            "Prepaid meter top-up reflected on the consumer dashboard within thirty seconds.",
            "No billing discrepancies occurred all year since our smart meter went online.",
            "Revised electricity bill removed the late fee promptly after bank proof upload.",
            "Monthly invoice reflects exact meter readings with zero hidden penalties.",
            "Quick auto-pay reconciliation and clear receipt history on the billing tab.",
        ],
        "neutral": [
            "Downloaded the monthly invoice PDF to verify net-metering rollover units.",
            "Billing cycle date for residential consumers shifted from the fifth to the tenth.",
            "Requested duplicate copies of the past six invoices for annual tax filing.",
            "Meter reader recorded the closing monthly reading at our premises this afternoon.",
            "Checking when annual security deposit interest is credited on consumer bills.",
            "Updated the registered email address for receiving monthly e-bills.",
            "Noticed a separate regulatory surcharge row added to the latest invoice template.",
            "Statement reflects two hundred forty units billed for the standard thirty-day period.",
            "Monthly electricity statement arrived via email with standard thirty-day meter logs.",
            "Comparing previous month's meter index with the current printed invoice.",
            "Submitted meter photograph on the self-billing form before the cutoff date.",
            "Invoice shows zero balance carried forward from the prior billing period.",
        ],
    },
    "voltage fluctuation": {
        "negative": [
            "Severe voltage spikes late at night damaged our refrigerator compressor.",
            "Low voltage under 165V stops air conditioners and borewell motors from starting.",
            "Household lights dim and brighten unpredictably throughout the evening peak.",
            "Voltage sags every afternoon, causing appliance stabilizers to trip repeatedly.",
            "Unbalanced three-phase voltage burned out our office UPS battery charger.",
            "Loose neutral wire on the distribution pole creates dangerous voltage surges.",
            "Workshop machinery stalls due to chronic phase-to-phase voltage imbalance.",
            "Evening voltage drops make LED fixtures flicker continuously across the lane.",
            "Voltage stays unstable between 155V and 260V whenever nearby pumps run.",
            "Post-restoration power surge fried two ceiling fans and a television adapter.",
            "Substation tap settings have not fixed the persistent low-voltage feeder issue.",
            "Voltage is not stable in our rural feeder during morning irrigation hours.",
            "Sudden high-voltage spike burnt out the microwave transformer last evening.",
            "Voltage never stays above 180V after seven in the evening in our lane.",
            "Frequent voltage swells keep triggering over-voltage cutoffs on home inverters.",
            "Poor neutral earthing causes wild voltage swings across neighboring houses.",
            "Equipment shuts off constantly because supply voltage fluctuates without warning.",
            "Low voltage makes fans spin slowly and refrigerators hum dangerously loud.",
        ],
        "positive": [
            "Voltage has stayed steady near 230V since the new transformer was commissioned.",
            "No more dimming lights or stabilizer alarms after the capacitor bank upgrade.",
            "Voltage stability across our industrial feeder has been rock solid all month.",
            "Field crew balanced the three-phase load and eliminated evening flickering.",
            "Consistent 230V supply through peak summer heat kept sensitive electronics safe.",
            "Tap-changer adjustment resolved the chronic low-voltage complaint immediately.",
            "Smart meter logs confirm voltage stayed within tight tolerance limits all week.",
            "Replacing the corroded service drop cable cured the voltage drop at our meter.",
            "Proactive phase balancing kept household supply smooth during high load.",
            "Steady voltage across all three phases supports uninterrupted clinic equipment.",
            "No voltage surges or brownout sags occurred throughout the peak heatwave.",
            "Line voltage has never fluctuated outside safe range since transformer servicing.",
            "Upgraded feeder regulator keeps household voltage rock steady day and night.",
            "Zero stabilizer trips recorded this month thanks to clean voltage control.",
        ],
        "neutral": [
            "Measured incoming supply at 228V this afternoon with a calibrated multimeter.",
            "Utility crew inspected pole transformer tap settings along our street today.",
            "Installed a whole-home surge protector while tracking hourly smart meter voltage.",
            "Observed a momentary two-second voltage dip during morning feeder switching.",
            "Reviewing daily minimum and maximum voltage logs on the consumer app.",
            "Technician tested phase-to-neutral readings at the neighborhood feeder pillar.",
            "Requested a formal forty-eight-hour voltage recorder check from the division.",
            "Noted a slight afternoon sag to 212V during peak cooling demand.",
            "Smart meter recorded phase voltage between 222V and 234V over the past day.",
            "Checking three-phase voltage balance readings at the main distribution board.",
            "Utility scheduled automatic tap-changer calibration at the local substation.",
            "Recorded baseline voltage measurements before connecting the workshop lathe.",
        ],
    },
    "supply quality": {
        "negative": [
            "Frequent harmonic distortion and micro-flickers reset laboratory instruments daily.",
            "Sagging exposed overhead wires spark dangerously whenever evening winds blow.",
            "Rusted junction box at the corner leaks sparks and causes intermittent flickering.",
            "Persistent transformer humming and brownouts corrupt workstation storage drives.",
            "Loose pole clamp connection makes lights flicker whenever heavy rain starts.",
            "Weathered bare conductors badly need replacement to stop frequent arcing.",
            "Poor earthing at the street distribution pillar caused shocks on damp walls.",
            "Unbalanced feeder loading leads to recurring single-phasing across homes.",
            "Faulty underground cable joint fails every few weeks causing dirty power.",
            "Micro-brownouts during peak load stall CNC equipment without tripping breakers.",
            "Transformer oil leak on the roadside pole has gone unaddressed for weeks.",
            "Supply quality is not clean enough for medical imaging units without conditioning.",
            "Electricity service has not been reliable this month due to constant flickering.",
            "Overhead junction box sparks loudly whenever moisture hits the bare joints.",
            "Continuous brownouts and frequency drift keep tripping our server power supplies.",
            "Service drop cable insulation is peeling and poses an immediate arcing hazard.",
            "Power quality deteriorates every evening with noticeable lamp flicker and hum.",
            "No preventive maintenance was done on the corroded feeder pillar despite complaints.",
        ],
        "positive": [
            "Underground cabling conversion made supply quality clean and flicker-free.",
            "Zero micro-interruptions or waveform glitches observed in our lab this quarter.",
            "Replacing bare overhead wires with insulated bunched cables boosted safety.",
            "Clean, stable power quality keeps hospital diagnostic machines running smoothly.",
            "Crew tightened loose pole hardware and washed insulators, ending all sparking.",
            "New ring main unit switchgear noticeably improved overall feeder stability.",
            "Preventive line patrolling and pruning kept supply spotless during monsoon gusts.",
            "Upgraded substation protection relays isolated faults without disturbing neighbors.",
            "Modernized earthing and sealed feeder pillars improved neighborhood safety.",
            "Satisfied with the clean, consistent electricity delivery across our zone.",
            "Electricity delivery has been reliable and free of flickers all quarter.",
            "No brownouts or line sparking occurred after the distribution box overhaul.",
            "Insulated aerial cables dramatically improved reliability during heavy storms.",
            "Our manufacturing floor gets clean, steady three-phase power without distortion.",
        ],
        "neutral": [
            "Patrol crew photographed overhead insulators along the main road for scheduling.",
            "Aerial bunched cable stringing is halfway finished in our residential sector.",
            "Power quality analyzer was attached at the distribution transformer for testing.",
            "Routine thermal imaging of substation transformers is underway this week.",
            "Submitted a pole alignment observation note for civil reinforcement review.",
            "Maintenance staff are replacing weathered cross-arms along the bypass line.",
            "Checking power factor readings on our commercial meter display.",
            "Completed preventive inspection checklist for the local feeder ring main unit.",
            "Engineers are logging harmonic distortion figures at the industrial substation.",
            "Scheduled insulator washing is planned along the coastal feeder tomorrow.",
            "Inspecting earthing resistance values at the apartment distribution panel.",
            "Feeder crew marked old service cables slated for underground conversion.",
        ],
    },
    "customer service": {
        "negative": [
            "Helpline kept me on hold for forty minutes before dropping the call unanswered.",
            "Complaint ticket was closed as resolved even though no technician ever visited.",
            "Division office staff gave contradictory paperwork instructions for name transfer.",
            "New meter connection request has sat pending for a month without any update.",
            "Consumer app crashes repeatedly whenever attaching a photo of a damaged pole.",
            "Automated chat bot offers generic replies and blocks escalation to a human agent.",
            "Field crew asked for extra documents not listed anywhere on the official portal.",
            "Nobody called back after we reported a live sparking wire emergency.",
            "Grievance ticket has remained stuck in assigned status for twelve days.",
            "Support desk provided the wrong office address for meter verification.",
            "Email support takes over a week to answer straightforward load-change questions.",
            "Service counter closed an hour before posted closing time without notice.",
            "Customer care agents never follow up on escalated meter replacement tickets.",
            "No confirmation SMS arrived after submitting an emergency fault complaint.",
            "Toll-free line drops calls repeatedly during evening outage hours.",
            "Portal ticket system does not allow attaching photos or tracking field visits.",
            "Helpdesk staff refused to accept valid ownership documents without reason.",
            "Complaint resolution took three weeks and still left the issue open.",
        ],
        "positive": [
            "Helpline representative was courteous, logged the fault quickly, and sent a ticket ID.",
            "WhatsApp grievance bot made reporting a blown pole fuse fast and simple.",
            "Sanctioned load increase was approved online within two days with zero office visits.",
            "Line technician called ahead and repaired our meter terminal professionally.",
            "Grievance cell followed up by phone to confirm our issue was fully fixed.",
            "Live SMS tracking links kept us updated through every stage of repair.",
            "Ownership transfer paperwork at the customer center took less than fifteen minutes.",
            "Appreciated the helpful engineer who inspected our service cable promptly.",
            "Site inspection for our new connection occurred the morning after online payment.",
            "Support team escalated our complaint quickly and resolved it the same afternoon.",
            "Customer service officer explained the meter testing steps patiently and clearly.",
            "Fast resolution of our name-change request without needing repeated visits.",
            "Mobile app ticket notifications keep consumers informed at every step.",
            "Responsive field crew fixed our junction box the very morning we called.",
        ],
        "neutral": [
            "Opened a support ticket on the consumer portal for meter seal inspection.",
            "Visited the zonal helpdesk to submit KYC verification forms for account transfer.",
            "Received automated reference number for our street-light inquiry.",
            "Posted office hours at the division service counter are nine-thirty to five-thirty.",
            "Spoke with the customer desk regarding steps for three-phase meter conversion.",
            "Uploaded identity proof on the utility website for profile verification.",
            "Waiting for the scheduled smart meter installation appointment slot.",
            "Confirmed via helpline that our request is queued for field inspection.",
            "Scheduled technician visit window is listed between two and four tomorrow.",
            "Checking ticket status code on the utility customer care portal.",
            "Submitted online form to update the registered consumer mobile number.",
            "Helpdesk issued an acknowledgement slip for the load modification request.",
        ],
    },
    "renewable energy": {
        "negative": [
            "Rooftop solar net-metering approval has been delayed four months past installation.",
            "Bi-directional meter is not configured to credit daytime solar power exports.",
            "High afternoon grid voltage trips our rooftop solar inverter offline repeatedly.",
            "Exported solar kilowatt-hours vanished from the latest billing summary.",
            "Technical interconnection rules for hybrid solar battery systems remain unclear.",
            "Local storehouse ran out of net meters, stalling commissioned solar rooftops.",
            "Feed-in tariff settlement for our community solar plant is six months overdue.",
            "Portal rejects valid safety certificates when uploading rooftop PV applications.",
            "Grid curtailment during windy afternoons wasted clean renewable generation.",
            "Net-metering inspection slot was postponed three times without prior notice.",
            "Frequent feeder frequency swings trigger anti-islanding shutdowns on our inverter.",
            "Solar subsidy disbursement has not arrived months after final commissioning.",
            "Net meter approval is not moving forward despite submitting all inspection papers.",
            "Solar export credits have never been synced with our smart meter dashboard.",
            "Wind and solar rooftop owners face arbitrary delays in grid synchronization.",
            "Micro-inverter disconnects every afternoon due to high distribution line voltage.",
            "Utility rejected our rooftop PV application without specifying any technical flaw.",
            "Zero export credit was recorded during sunny summer weeks after meter swap.",
        ],
        "positive": [
            "Rooftop solar net-metering went live in two weeks and export credits show clearly.",
            "Generating surplus clean solar energy reduced our electricity bill by seventy percent.",
            "Online solar subsidy tracker is transparent and disbursed funds right on time.",
            "Bi-directional smart meter displays hourly grid import and solar export cleanly.",
            "Technical feasibility clearance for our commercial solar array arrived smoothly.",
            "Daytime solar paired with off-peak EV charging cut household energy costs sharply.",
            "Utility engineer completed net-meter testing professionally at our school.",
            "Glad to see growing solar and wind capacity supplying the regional grid.",
            "Exported over four hundred clean kilowatt-hours without a single inverter trip.",
            "Green open-access energy application for our facility was processed efficiently.",
            "Rooftop PV interconnection was approved rapidly with zero unnecessary site visits.",
            "Clean energy generation credits offset almost our entire summer cooling bill.",
            "Bi-directional net meter works seamlessly with our hybrid solar battery setup.",
            "Utility green energy program makes switching to certified renewables effortless.",
        ],
        "neutral": [
            "Submitted rooftop solar feasibility paperwork for a five-kilowatt home array.",
            "Bi-directional meter was installed today; awaiting the first monthly export cycle.",
            "Comparing net-metering and gross-metering guidelines published by the regulator.",
            "Rooftop solar inverter generated eighteen kilowatt-hours under clear skies today.",
            "Booked technical inspection date for grid-tied photovoltaic commissioning.",
            "Reviewing time-of-day solar export credit rules in the latest utility circular.",
            "Connected battery storage telemetry alongside the bi-directional utility meter.",
            "Inquired about green tariff certification for our commercial building.",
            "Uploaded inverter datasheet and single-line diagram to the solar portal.",
            "Checking maximum sanctioned rooftop PV capacity for a three-phase home.",
            "Net-metering commissioning report was signed by the sub-division engineer.",
            "Tracking cumulative monthly solar generation vs grid import figures.",
        ],
    },
    "electricity pricing": {
        "negative": [
            "Recent residential tariff hike made monthly electricity unaffordable for families.",
            "Evening time-of-day peak surcharge is far too steep for small workshops.",
            "Fixed monthly demand fees climbed again even when our shop used minimal power.",
            "Fuel cost adjustment jumped sharply on this bill with zero explanation.",
            "Commercial slab tariffs penalize small neighborhood stores unfairly.",
            "Overnight EV charging rate is barely lower than daytime peak electricity pricing.",
            "Steep slab jump past three hundred units causes severe summer bill shock.",
            "Cross-subsidy charges make grid electricity uncompetitive for small factories.",
            "Utility failed to communicate the new seasonal tariff slabs clearly.",
            "Minimum monthly charge feels excessive for rarely occupied seasonal properties.",
            "Wrong tariff category code applied domestic rates higher than agricultural rates.",
            "Electricity duty percentage rose quietly in the latest quarterly tariff order.",
            "Tariff rates are not fair for small workshops operating during daytime shifts.",
            "Steep peak-hour pricing makes running heat pumps unaffordable in winter evenings.",
            "Sudden fuel adjustment surcharge added twenty percent to per-unit power prices.",
            "No advance public notice was issued before raising fixed per-kilowatt charges.",
            "Commercial electricity rate is excessively high compared to neighboring districts.",
            "Time-of-day pricing rules penalize households unable to shift evening cooking load.",
        ],
        "positive": [
            "Off-peak nighttime rate discount lets us run EV charging and laundry cheaply.",
            "Lifeline tariff slab keeps basic household electricity affordable for low usage.",
            "Online tariff calculator makes estimating monthly costs simple and accurate.",
            "Dedicated EV charging tariff is noticeably cheaper than standard commercial rates.",
            "Predictable annual tariff schedule helps our business plan operating budgets.",
            "Smart meter price alerts help our household shift heavy loads to cheaper hours.",
            "Competitive green energy pricing encourages businesses to pick renewable power.",
            "Clear regulatory breakdown explains fuel pass-through rates transparently.",
            "Subsidized solar feeder rates lowered agricultural pumping expenses locally.",
            "Reduced off-peak industrial pricing improved our manufacturing margins.",
            "Hourly spot price visibility helps us save money without sacrificing comfort.",
            "Fair tiered electricity pricing rewards energy conservation every month.",
            "Lower weekend tariff window makes running heavy appliances very economical.",
            "Transparent rate structure with zero unexpected tariff surcharges this quarter.",
        ],
        "neutral": [
            "State electricity regulator released draft retail tariff slabs for next fiscal year.",
            "Comparing peak and off-peak per-unit rates between six and ten in the evening.",
            "Checked updated energy charge schedule published on the utility website.",
            "Public consultation hearing on retail tariff revision is scheduled next week.",
            "Reviewing fixed charge per kilowatt of sanctioned load for our office connection.",
            "Updated domestic consumption slab thresholds take effect next billing cycle.",
            "Checking whether home EV chargers require a separate metered tariff connection.",
            "Downloaded the official tariff order document for commercial rate categories.",
            "Regulator published current fuel surcharge rate per kilowatt-hour online.",
            "Reviewing time-of-use rate hours listed in the revised electricity schedule.",
            "Checked threshold unit slab limits for subsidized residential consumers.",
            "Comparing commercial vs industrial per-unit electricity tariff tables.",
        ],
    },
    "other": {
        "negative": [
            "Junction streetlights have stayed dark for two weeks, creating pedestrian hazards.",
            "Overgrown tree branches touching high-tension wires need urgent trimming.",
            "Unlocked and broken meter enclosure on the public sidewalk poses a shock risk.",
            "Utility trench dug for underground cable work was left unpaved outside our gate.",
            "Abandoned concrete pole near the bus shelter obstructs road visibility.",
            "Web portal one-time password fails repeatedly during account login.",
            "Smart meter LCD screen went completely blank at our residence.",
            "No safety cones or barricades were placed around the open feeder trench.",
            "Decommissioned old meter was left behind after connection closure.",
            "Password reset link expires before the verification email arrives.",
            "Tangled third-party telecom cables are pulling down our street utility pole.",
            "Visible sparks from the streetlight timer box alarmed nearby residents.",
            "Streetlights have not worked along the hospital lane since last Friday.",
            "Broken concrete pole base near the school gate needs urgent replacement.",
            "Smart meter display never lights up when pressing the consumption check button.",
            "Open cable pit without warning tape poses a hazard to evening pedestrians.",
            "Consumer portal password reset is not working on mobile browsers.",
            "Rusted meter cabinet door hangs loose near the main apartment entrance.",
        ],
        "positive": [
            "Line crew trimmed overhanging tree limbs away from power lines before storms.",
            "Newly installed LED streetlights brighten the entire avenue reliably every night.",
            "Contractors neatly repaved the footpath immediately after cable trenching.",
            "Smart meter upgrade across our apartment block ran smoothly and quickly.",
            "Energy conservation tips on the utility portal helped cut standby waste.",
            "Safety team repaired and locked every roadside feeder pillar near the school.",
            "Mobile app interface and outage map are intuitive and responsive.",
            "Leaning wooden pole was safely relocated away from our driveway entrance.",
            "Community electrical safety demonstration in our ward was informative and practical.",
            "Site cleanup after emergency underground jointing finished cleanly the same day.",
            "New tamper-proof meter boxes improved safety in our residential hallway.",
            "Streetlight repair team replaced faulty LED fixtures within twenty-four hours.",
            "Helpful energy audit checklist on the website reduced our standby consumption.",
            "Tree-pruning crew cleared all branches safely without damaging garden fences.",
        ],
        "neutral": [
            "Technicians affixed QR asset tags to distribution poles along our street today.",
            "Smart meter rollout survey team visited residential blocks this morning.",
            "Updated emergency SMS contact phone number on our consumer account profile.",
            "Streetlight dusk-to-dawn timer switch was recalibrated for winter sunset hours.",
            "Noticed underground power duct marker flags placed along the main avenue.",
            "Completed the annual household electrical safety checklist on the portal.",
            "Submitted an application to relocate our residential meter board during renovation.",
            "Checking smart meter cellular signal strength inside the basement meter room.",
            "Utility posted seasonal electrical safety tips on the community notice board.",
            "Survey crew mapped streetlight pole coordinates along the ring road.",
            "Scheduled safety audit of apartment meter rooms is set for next Wednesday.",
            "Updated residential profile notification preferences in the consumer app.",
        ],
    },
}


def extract_realworld_osf() -> tuple[int, dict[str, int]]:
    """Parse CC BY 4.0 OSF Excel file, filter referral spam/noise, deduplicate, and save CSV."""
    if not RAW_OSF_XLSX.exists():
        raise FileNotFoundError(f"Missing real-world OSF dataset at {RAW_OSF_XLSX}")

    with zipfile.ZipFile(RAW_OSF_XLSX) as zf:
        ns = {"a": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
        ss_root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
        shared_strings = [
            "".join(t.text or "" for t in si.iter("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t"))
            for si in ss_root.findall("a:si", ns)
        ]
        ws = ET.fromstring(zf.read("xl/worksheets/sheet1.xml"))
        all_rows = ws.findall(".//a:sheetData/a:row", ns)

    def read_row(row_el: ET.Element) -> dict[str, str]:
        vals: dict[str, str] = {}
        for cell in row_el.findall("a:c", ns):
            col_ref = "".join(ch for ch in cell.attrib.get("r", "") if ch.isalpha())
            cell_type = cell.attrib.get("t")
            v_el = cell.find("a:v", ns)
            if v_el is None:
                is_el = cell.find("a:is", ns)
                text_val = (
                    "".join(x.text or "" for x in is_el.iter("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t"))
                    if is_el is not None
                    else ""
                )
            elif cell_type == "s":
                text_val = shared_strings[int(v_el.text)]
            else:
                text_val = v_el.text or ""
            vals[col_ref] = text_val
        return vals

    seen_texts: set[str] = set()
    kept_rows: list[dict[str, str]] = []
    stats = {"raw_rows": len(all_rows) - 1, "spam_filtered": 0, "short_or_empty": 0, "duplicates_removed": 0}

    for row_el in all_rows[1:]:
        rv = read_row(row_el)
        app_name = rv.get("A", "").strip()
        platform = rv.get("B", "").strip()
        review_id = rv.get("C", "").strip()
        raw_text = re.sub(r"\s+", " ", rv.get("E", "")).strip()
        rating_str = rv.get("F", "").strip()

        if not raw_text or len(raw_text) < 15 or len(raw_text.split()) < 3:
            stats["short_or_empty"] += 1
            continue
        if SPAM_PATTERNS.search(raw_text):
            stats["spam_filtered"] += 1
            continue

        dedup_key = raw_text.lower()
        if dedup_key in seen_texts:
            stats["duplicates_removed"] += 1
            continue
        seen_texts.add(dedup_key)

        try:
            rating = int(float(rating_str))
        except ValueError:
            continue

        if rating <= 2:
            weak_sentiment = "negative"
        elif rating == 3:
            weak_sentiment = "neutral"
        else:
            weak_sentiment = "positive"

        kept_rows.append(
            {
                "record_id": f"osf_{review_id or len(kept_rows)+1}",
                "text": raw_text,
                "weak_sentiment_from_rating": weak_sentiment,
                "rating": str(rating),
                "app_name": app_name,
                "source_platform": platform,
                "dataset_origin": "osf_cc_by_4_real",
                "is_synthetic": "False",
            }
        )

    with OUT_REALWORLD_CSV.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "record_id",
                "text",
                "weak_sentiment_from_rating",
                "rating",
                "app_name",
                "source_platform",
                "dataset_origin",
                "is_synthetic",
            ],
        )
        writer.writeheader()
        writer.writerows(kept_rows)

    stats["kept_rows"] = len(kept_rows)
    return len(kept_rows), stats


def generate_synthetic_dataset() -> tuple[int, dict[str, int]]:
    """Generate clearly labeled synthetic dataset with template_group IDs for leak-free group splits."""
    durations = ["two hours", "four hours", "six hours"]
    minutes_opts = ["fifteen", "twenty", "thirty"]
    rows: list[dict[str, str]] = []
    rec_num = 1

    for category, sentiments in SYNTHETIC_PHRASINGS.items():
        for sentiment, phrasings in sentiments.items():
            for grp_idx, tmpl in enumerate(phrasings):
                group_id = f"{category.replace(' ', '_')}_{sentiment}_{grp_idx}"
                if "{dur}" in tmpl or "{mins}" in tmpl:
                    # Up to 3 mild surface variations inside the SAME template_group
                    # so group splitting keeps all variants of a phrasing in a single split.
                    variants = durations if "{dur}" in tmpl else minutes_opts
                    for v in variants:
                        text = tmpl.format(dur=v, mins=v)
                        rows.append(
                            {
                                "record_id": f"syn_{rec_num:04d}",
                                "text": text,
                                "sentiment": sentiment,
                                "issue_category": category,
                                "template_group": group_id,
                                "dataset_origin": "synthetic_energypulse",
                                "is_synthetic": "True",
                            }
                        )
                        rec_num += 1
                else:
                    rows.append(
                        {
                            "record_id": f"syn_{rec_num:04d}",
                            "text": tmpl,
                            "sentiment": sentiment,
                            "issue_category": category,
                            "template_group": group_id,
                            "dataset_origin": "synthetic_energypulse",
                            "is_synthetic": "True",
                        }
                    )
                    rec_num += 1

    with OUT_SYNTHETIC_CSV.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "record_id",
                "text",
                "sentiment",
                "issue_category",
                "template_group",
                "dataset_origin",
                "is_synthetic",
            ],
        )
        writer.writeheader()
        writer.writerows(rows)

    counts = {
        "total": len(rows),
        "unique_template_groups": len({r["template_group"] for r in rows}),
        "positive": sum(1 for r in rows if r["sentiment"] == "positive"),
        "negative": sum(1 for r in rows if r["sentiment"] == "negative"),
        "neutral": sum(1 for r in rows if r["sentiment"] == "neutral"),
    }
    return len(rows), counts


def main() -> None:
    real_n, real_stats = extract_realworld_osf()
    syn_n, syn_stats = generate_synthetic_dataset()
    print(f"[prepare_datasets] Real-world CC BY 4.0 OSF -> {OUT_REALWORLD_CSV}: {real_stats}")
    print(f"[prepare_datasets] Synthetic labeled dataset -> {OUT_SYNTHETIC_CSV}: {syn_stats}")


if __name__ == "__main__":
    main()
