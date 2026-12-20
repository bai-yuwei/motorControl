"""Top-side assembly and harness legends, viewed looking down on the board."""
REFS = {
    'F1': (78.5,63), 'D1': (71,61.5), 'D2': (60.8,32), 'U1': (69,46),
    'L1': (56.5,32.2), 'C1': (79,36.3), 'C2': (74.6,37.6), 'C3': (69,35),
    'C4': (50,44), 'C5': (51,47.5),'C6': (62,46.7),'C7': (62,52.5),
    'R1': (65.8,49.7), 'R2': (70,49.7),'R3': (56.7,49.2),
    'R4': (75,46.1), 'R5': (62.4,40.35), 'R6': (58.8,43.6),
    'R7': (20,42.3), 'R8': (20,49.7), 'R9': (66,10.3), 'R10': (66,17.7),
    'R11': (35.5,24), 'R12': (35.5,34), 'C8': (35.5,27), 'C9': (35.5,37),
    'R13': (59,27.8),
    **{f'R{n}': (26.4,18+(n-14)*4) for n in range(14,18)}
}


def legends(label):
    def column(x,y,values):
        for i,s in enumerate(values.split()):
            label(s,x,y+2.54*i)

    label('D22   /   F411',14,66,1.6)
    label('REV B    12V DC',14,69,1)
    label('1A  5V TEST',14,72,.9)
    label('J1    12V IN   +TIP',92,51.8,.95)
    label('J2  RET  IN',80.54,67.3)
    label('J3  +12  G',66.54,67.3)
    label('J4  M+  M-',50.54,67.3)
    label('J5  M+  M-',36.54,67.3)
    label('IBT OUT',50.54,65.5)
    label('MOTOR',36.54,65.5)
    label('IBT DC',62.8,65.5)
    label('SWITCH',87.8,67.3)
    label('TP1 12V',82,47.3)
    label('TP2 5V',53.3,54.8)
    label('TP3 GND',74,54.7)
    label('MP1584   /   5V',64,56,1.05)
    label('J6  USB ^  J7',37.62,2.5,.84)
    label('WEACT F411',37.62,7,1)
    label('J8',37.62,44.5)
    label('3V  IO  CK  G',37.62,50,.8)
    label('J9  SWD',37.62,54.6)
    label('3V  G   IO  CK',37.62,60.2,.8)
    label('J10 IBT-2',4,21.25,.84,90)
    label('5V RI< RE> RP>',12.8,17.2,.8)
    label('G  LI< LE> LP>',12.8,25.3,.8)
    label('JP17 R',10,29.4)
    label('JP18 L',18,29.4)
    label('3V3 > EN',14,37)
    label('JP19  5V',20,53.4)
    label('OPEN FOR USB',20,61)
    for j,x,s in [(11,56,'E5'),(12,9,'E6')]:
        label(f'J{j}  HX711  {s}',x+4.6,2.1)
        column(x+4.2,5,'5V 3V3 GND DT< CK>')
    label('J13 ENC',77,3)
    column(79.6,6,'3V3 GND A< B<')
    label('J14 I2C',9,38.5)
    column(13.3,41,'3V3 GND SCL SDA')
    label('J15 UART',90,16)
    column(94.6,19,'REF GND TX> RX<')
    label('3V3 ONLY',90,29.3)
    label('J16 FSR DNP',70,21.3)
    column(74,24,'3V3 ADC')

