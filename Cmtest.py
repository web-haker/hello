"""
এই স্ক্রিপ্টটা দুইটা জিনিস চেক করে:

১. Boot Time Gap Analysis: 
   আপনি যখন Restart চাপেন (Event 1074) আর Windows আসলে কখন 
   পুরোপুরি বুট করে (Event 12), তার মধ্যে সময়ের ব্যবধান হিসাব করে।
   স্বাভাবিক restart-এ এটা ৩০-৯০ সেকেন্ডের মধ্যে হওয়ার কথা।
   যদি এর চেয়ে অনেক বেশি সময় লাগে (কয়েক মিনিট/ঘন্টা), তাহলে বোঝা যাবে
   PC অনেকক্ষণ BIOS/POST-এ আটকে ছিল বা বারবার ব্যর্থ হয়ে আবার চেষ্টা করেছে।

২. BIOS/Hardware তথ্য (WMI দিয়ে)

চালানোর আগে ইনস্টল করুন:
    pip install pywin32 wmi
"""

import win32evtlog
import datetime

def get_events_by_id(event_ids, days_back=30):
    server = 'localhost'
    log_type = 'System'
    hand = win32evtlog.OpenEventLog(server, log_type)
    flags = win32evtlog.EVENTLOG_BACKWARDS_READ | win32evtlog.EVENTLOG_SEQUENTIAL_READ

    cutoff_date = datetime.datetime.now() - datetime.timedelta(days=days_back)
    found = []

    while True:
        events = win32evtlog.ReadEventLog(hand, flags, 0)
        if not events:
            break
        for event in events:
            event_time = event.TimeGenerated
            if event_time < cutoff_date:
                win32evtlog.CloseEventLog(hand)
                return found
            eid = event.EventID & 0xFFFF
            if eid in event_ids:
                found.append({'time': event_time, 'id': eid, 'source': event.SourceName})

    win32evtlog.CloseEventLog(hand)
    return found


def analyze_boot_gaps():
    print("=" * 65)
    print("বুট টাইম গ্যাপ অ্যানালাইসিস (Shutdown -> পরবর্তী Boot)")
    print("=" * 65)

    # 1074 = shutdown/restart initiated, 12 = OS start (Windows boot complete)
    shutdowns = get_events_by_id([1074])
    boots = get_events_by_id([12])

    all_events = sorted(shutdowns + boots, key=lambda x: x['time'])

    last_shutdown = None
    gaps = []

    for e in all_events:
        if e['id'] == 1074:
            last_shutdown = e['time']
        elif e['id'] == 12 and last_shutdown:
            gap = (e['time'] - last_shutdown).total_seconds()
            gaps.append({
                'shutdown_time': last_shutdown,
                'boot_time': e['time'],
                'gap_seconds': gap
            })
            last_shutdown = None

    if not gaps:
        print("কোনো matching shutdown->boot pair পাওয়া যায়নি।")
        return

    print(f"{'Shutdown সময়':<22}{'Boot সময়':<22}{'ব্যবধান'}")
    print("-" * 65)

    suspicious_count = 0
    for g in sorted(gaps, key=lambda x: x['shutdown_time'], reverse=True):
        gap_min = g['gap_seconds'] / 60
        flag = ""
        if gap_min > 3:  # স্বাভাবিক restart এর চেয়ে বেশি সময়
            flag = "  ⚠️ অস্বাভাবিক বিলম্ব (BIOS-এ আটকে থাকার সম্ভাবনা)"
            suspicious_count += 1
        print(f"{str(g['shutdown_time']):<22}{str(g['boot_time']):<22}{gap_min:.1f} মিনিট{flag}")

    print("-" * 65)
    print(f"\nমোট {len(gaps)}টি restart-এর মধ্যে {suspicious_count}টি-তে অস্বাভাবিক বিলম্ব পাওয়া গেছে।")
    if suspicious_count > 0:
        print("এই বিলম্বগুলো নির্দেশ করে যে PC BIOS/POST স্টেজে সমস্যায় পড়েছিল,")
        print("Windows লোড হওয়ার আগেই — যা মাদারবোর্ড/BIOS সমস্যার সাথে সামঞ্জস্যপূর্ণ।")


def get_bios_info():
    print("\n" + "=" * 65)
    print("BIOS / Hardware তথ্য")
    print("=" * 65)
    try:
        import wmi
        c = wmi.WMI()
        for bios in c.Win32_BIOS():
            print(f"BIOS Manufacturer: {bios.Manufacturer}")
            print(f"BIOS Version: {bios.SMBIOSBIOSVersion}")
            print(f"BIOS Release Date: {bios.ReleaseDate}")
        for board in c.Win32_BaseBoard():
            print(f"Motherboard Manufacturer: {board.Manufacturer}")
            print(f"Motherboard Product: {board.Product}")
            print(f"Motherboard Serial: {board.SerialNumber}")
    except ImportError:
        print("এটা চালাতে 'pip install wmi' করতে হবে।")


if __name__ == "__main__":
    analyze_boot_gaps()
    get_bios_info()
