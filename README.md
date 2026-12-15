# JFET Self-Bias Analyzer (N-channel, DC)

โปรแกรม Python แบบ CLI สำหรับคำนวณและแสดงผลวงจร **N-channel JFET Self-Bias**  
ตามแบบจำลอง Shockley (DC) และพล็อตกราฟ Transfer Characteristic พร้อมจุดทำงาน Q-point

## สิ่งที่โปรแกรมทำ
- รับค่าอินพุต: `VDD (V)`, `RD (kΩ)`, `RS (kΩ)`, `IDSS (mA)`, `VP (V)` (หน่วยคงที่ mA/kΩ/V)
- คำนวณ Transfer Characteristic ด้วยสมการ Shockley: `ID = IDSS * (1 - VGS/VP)^2`
- ตรวจช่วงโมเดล:
  - `VP <= VGS <= 0` ใช้สมการ Shockley
  - `VGS <= VP` เป็น Cutoff (`ID = 0`)
  - `VGS > 0` อยู่นอกขอบเขตของ Lab (ไม่ใช้สมการกำลังสองต่อ)
- คำนวณจุดทำงาน Self-Bias (`VGS = -ID*RS`) และเลือกเฉพาะ Physical Root
- แสดงผล `VGSQ`, `IDQ`, `VDSQ` และสถานะการทำงาน
- ตรวจเงื่อนไข Saturation: `VDS >= VGS - VP` (ถ้าไม่ผ่านจะแสดง WARNING)
- แสดงการคำนวณสเกลกราฟ (แกน X/Y: min, max, range, step, ticks)
- วาดรูปวงจร Self-Bias และกราฟ `ID-VGS` ด้วย matplotlib แล้วบันทึกเป็น PNG

## โครงสร้างโปรเจกต์
```text
jfet-analyzer/
├── main.py
├── src/
│   ├── jfet_model.py      # Shockley model, validation, transfer points, scale calculation
│   └── self_bias.py       # Self-bias Q-point solver + saturation check
├── outputs/
│   └── result.png         # ภาพผลลัพธ์ที่โปรแกรมสร้าง
└── README.md
```

## ความต้องการระบบ
- Python 3.10+ (ทดสอบกับ Python 3.14)
- `matplotlib` (สำหรับพล็อตกราฟ)

ติดตั้ง matplotlib (ถ้ายังไม่มี):
```bash
py -3 -m pip install matplotlib
```

## วิธีรัน

### 1) เว็บ (คำนวณแบบเรียลไทม์) — แนะนำ
เปิดไฟล์นี้ในเบราว์เซอร์:
```text
web/index.html
```
หรือดับเบิลคลิก `jfet-analyzer/web/index.html`  
ใส่ค่า `VDD, RD, RS, IDSS, VP` แล้วผลลัพธ์/กราฟ/วงจรจะอัปเดตทันที

### 2) แบบโต้ตอบ (CLI)
```bash
py -3 main.py
```
แล้วกรอกค่า เช่น:
- `VDD = 15`
- `RD = 2`
- `RS = 1`
- `IDSS = 8`
- `VP = -4`

### 3) แบบระบุค่าทาง command line (สะดวกสำหรับทดสอบ)
```bash
py -3 main.py --vdd 15 --rd 2 --rs 1 --idss 8 --vp -4
```

## ตัวอย่างผลลัพธ์ (กรณี J4)
อินพุต: `VDD=15V, RD=2kΩ, RS=1kΩ, IDSS=8mA, VP=-4V`

ผลลัพธ์ที่ได้:
- `VGSQ = -2 V`
- `IDQ = 2 mA`
- `VDSQ = 9 V`
- `Status: Saturation region (Shockley valid)`

## ตัวอย่างกรณีเตือน (Model not applicable)
อินพุต: `VDD=6V, RD=2kΩ, RS=1kΩ, IDSS=8mA, VP=-4V`
- โปรแกรมยังคำนวณจุดตัดทางคณิตศาสตร์ แต่จะเตือนว่า `VDS < VGS - VP` จึงไม่ผ่านเงื่อนไข Saturation

## หมายเหตุ
- โปรแกรมนี้ใช้โมเดล DC แบบอุดมคติสำหรับการเรียนการสอน (Lab 5)
- หน่วยถูกล็อกเป็น `mA, kΩ, V` เพื่อให้สอดคล้องกัน (`mA * kΩ = V`)
- ไม่ครอบคลุม MOSFET, AC analysis, หรือการจำลอง SPICE
