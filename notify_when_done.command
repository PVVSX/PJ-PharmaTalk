#!/bin/bash
# รอจน whisper_ablation.py จบ แล้วส่งเสียง + แจ้งเตือน (ไม่กระทบตัวที่รันอยู่)
echo "รอ ablation เสร็จ... (ปิดหน้าต่างนี้เพื่อยกเลิก)"
sleep 30
while pgrep -f whisper_ablation.py >/dev/null; do sleep 20; done
osascript -e 'display notification "ablation เสร็จแล้ว" with title "PharmaLog AI" sound name "Glass"'
for i in 1 2 3 4 5 6; do afplay /System/Library/Sounds/Glass.aiff; done
say -v Kanya "การทดสอบเสร็จแล้ว" 2>/dev/null || say "The test is finished"
read -p "ablation เสร็จแล้ว กด Enter เพื่อปิด"
