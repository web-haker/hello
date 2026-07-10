# -*- coding: utf-8 -*-
"""
এই স্ক্রিপ্টটা হার্ডওয়্যার-সম্পর্কিত সমস্যার আরও গভীর প্রমাণ খুঁজে বের করে:

১. WHEA-Logger events: Windows-এর hardware error detection system।
   এটা memory, CPU, PCIe/chipset সংক্রান্ত সমস্যা রেকর্ড করে যখন PC 
   সফলভাবে বুট হয়ে কিছুক্ষণ চলে। মাদারবোর্ডের কোনো অংশ intermittent 
   fail করলে এখানে ধরা পড়ার সম্ভাবনা আছে।

২. Reliability Monitor records: Windows নিজে hardware/driver সমস্যার 
   একটা history রাখে, মাঝে মাঝে টেক্সট description সহ।

সতর্কতা: BIOS/POST স্টেজের সমস্যা (Windows লোড হওয়ার আগেই) এই লগে 
নাও থাকতে পারে, কারণ তখন Windows চলছেই না। এটা মূলত bonus 
তথ্যের জন্য, প্রধান প্রমাণ হিসেবে না।

চালানোর আগে ইনস্টল করুন:
    pip install pywin32 wmi
"""

import win32evtlog
import datetime


def check_whea_errors(days_back=60):
    print("=" * 65)
    print("WHEA-Logger (Hardware Error) চেক করা হচ্ছে")
    print("=" * 65)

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
                print_whea_results(found)
                return
            if event.SourceName and 'WHEA' in event.SourceName:
                msg = ""
                try:
                    if event.StringInserts:
                        msg = " | ".join(str(s) for s in event.StringInserts)
                except Exception:
                    pass
                found.append({
                    'time': event_time,
                    'id': event.EventID & 0xFFFF,
                    'source': event.SourceName,
                    'message': msg
                })

    win32evtlog.CloseEventLog(hand)
    print_whea_results(found)


def print_whea_results(events):
    if not events:
        print("গত ৬০ দিনে কোনো WHEA hardware error পাওয়া যায়নি।")
        print("(এর মানে এই না যে হার্ডওয়্যারে সমস্যা নেই — শুধু এটাই যে")
        print(" যখন PC সফলভাবে চালু ছিল, তখন এই ধরনের error ধরা পড়েনি।)")
        return

    print(f"মোট {len(events)}টি WHEA hardware error event পাওয়া গেছে:\n")
    for e in sorted(events, key=lambda x: x['time'], reverse=True):
        print(f"সময়: {e['time']}  |  Event ID: {e['id']}  |  Source: {e['source']}")
        if e['message']:
            print(f"   বিস্তারিত: {e['message'][:200]}")
        print()


def check_reliability_records(days_back=60):
    print("=" * 65)
    print("Windows Reliability Monitor রেকর্ড চেক করা হচ্ছে")
    print("=" * 65)
    try:
        import wmi
        c = wmi.WMI()
        cutoff_date = datetime.datetime.now() - datetime.timedelta(days=days_back)

        records = c.Win32_ReliabilityRecords()
        relevant = []

        for r in records:
            try:
                # WMI timestamp ফরম্যাট থেকে datetime এ কনভার্ট করা
                ts = r.TimeGenerated
                dt = datetime.datetime.strptime(ts.split('.')[0], '%Y%m%d%H%M%S')
                if dt < cutoff_date:
                    continue
                # SourceName এ hardware/kernel/BIOS related কিনা চেক
                source = (r.SourceName or "").lower()
                message = (r.Message or "")
                if any(keyword in source for keyword in ['kernel', 'bios', 'hardware', 'whea', 'power']):
                    relevant.append({'time': dt, 'source': r.SourceName, 'message': message})
            except Exception:
                continue

        if not relevant:
            print("সংশ্লিষ্ট কোনো hardware/kernel/BIOS reliability record পাওয়া যায়নি।")
        else:
            print(f"মোট {len(relevant)}টি সংশ্লিষ্ট রেকর্ড পাওয়া গেছে:\n")
            for r in sorted(relevant, key=lambda x: x['time'], reverse=True):
                print(f"সময়: {r['time']}  |  Source: {r['source']}")
                if r['message']:
                    print(f"   বার্তা: {r['message'][:200]}")
                print()

    except ImportError:
        print("এটা চালাতে 'pip install wmi' করতে হবে।")
    except Exception as ex:
        print(f"Reliability records পড়তে সমস্যা হয়েছে: {ex}")


if __name__ == "__main__":
    check_whea_errors(days_back=60)
    print()
    check_reliability_records(days_back=60)
