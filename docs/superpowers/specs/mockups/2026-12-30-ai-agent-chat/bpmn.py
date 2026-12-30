# Sinh chat.incident.bpmn (flow mẫu) kèm toạ độ sơ đồ
import sys
T,UT,G,E='serviceTask','userTask','exclusiveGateway','endEvent'
nodes=[ # id, type, name, attrs, x, y, w, h
 ('evtStart','startEvent','Nhận tin nhắn','',160,222,36,36),
 ('taskAnalyze',T,'AI xử lý','dt:block="chat.ai" dt:modelRole="assist" dt:retry="1"',260,200,120,80),
 ('gwResult',G,'Kết quả?','dt:block="branch"',450,215,50,50),
 ('taskReply',T,'Trả kết quả và file','dt:block="chat.reply"',600,200,120,80),
 ('evtDone',E,'Xong','dt:block="done"',800,222,36,36),
 ('gwRounds',G,'Còn lượt hỏi?','dt:block="rounds" dt:maxRounds="5"',450,350,50,50),
 ('userTaskAsk',UT,'Hỏi người dùng','dt:block="chat.ask" dt:maxWaitMinutes="10080"',260,335,120,80),
 ('evtTooMany',E,'Dừng: hỏi quá 5 lần','dt:block="stop"',600,357,36,36),
 ('evtBlocked',E,'Dừng: AI từ chối','dt:block="stop"',457,80,36,36),
]
flows=[ # id, from, to, name, when, points
 ('flow1','evtStart','taskAnalyze','','',[(196,240),(260,240)]),
 ('flow2','taskAnalyze','gwResult','','',[(380,240),(450,240)]),
 ('flow3','gwResult','taskReply','Xong','done',[(500,240),(600,240)]),
 ('flow4','taskReply','evtDone','','',[(720,240),(800,240)]),
 ('flow5','gwResult','gwRounds','Cần hỏi','need_input',[(475,265),(475,350)]),
 ('flow6','gwRounds','userTaskAsk','Còn lượt','retry',[(450,375),(380,375)]),
 ('flow7','userTaskAsk','taskAnalyze','','',[(320,335),(320,280)]),
 ('flow8','gwRounds','evtTooMany','Quá 5 lần','over',[(500,375),(600,375)]),
 ('flow9','gwResult','evtBlocked','Từ chối','blocked',[(475,215),(475,116)]),
]
x=['<?xml version="1.0" encoding="UTF-8"?>','<bpmn:definitions xmlns:bpmn="http://www.omg.org/spec/BPMN/20100524/MODEL" xmlns:bpmndi="http://www.omg.org/spec/BPMN/20100524/DI" xmlns:di="http://www.omg.org/spec/DD/20100524/DI" xmlns:dc="http://www.omg.org/spec/DD/20100524/DC" xmlns:dt="urn:devtool:flow" id="defs" targetNamespace="urn:devtool:flow">','  <bpmn:process id="chat.incident" isExecutable="true">']
for i,t,n,a,*_ in nodes: x.append(f'    <bpmn:{t} id="{i}" name="{n}"{" "+a if a else ""} />')
for i,s,t,n,w,_ in flows:
    x.append(f'    <bpmn:sequenceFlow id="{i}" sourceRef="{s}" targetRef="{t}"'+(f' name="{n}" dt:when="{w}"' if n else '')+' />')
x+=['  </bpmn:process>','  <bpmndi:BPMNDiagram id="diagram">','    <bpmndi:BPMNPlane id="plane" bpmnElement="chat.incident">']
for i,t,n,a,px,py,w,h in nodes: x.append(f'      <bpmndi:BPMNShape id="{i}_di" bpmnElement="{i}"><dc:Bounds x="{px}" y="{py}" width="{w}" height="{h}" /></bpmndi:BPMNShape>')
for i,*_,pts in flows: x.append(f'      <bpmndi:BPMNEdge id="{i}_di" bpmnElement="{i}">'+''.join(f'<di:waypoint x="{a}" y="{b}" />' for a,b in pts)+'</bpmndi:BPMNEdge>')
LABELS={'gwResult':(504,252,60,14),'evtBlocked':(424,58,104,14),'flow5':(484,298,50,14),'flow9':(484,160,44,14)}
for k,(a,b,c,d) in LABELS.items():
    j=next(n for n,l in enumerate(x) if f'id="{k}_di"' in l)
    close='</bpmndi:BPMNShape>' if 'BPMNShape' in x[j] else '</bpmndi:BPMNEdge>'
    x[j]=x[j].replace(close, f'<bpmndi:BPMNLabel><dc:Bounds x="{a}" y="{b}" width="{c}" height="{d}" /></bpmndi:BPMNLabel>'+close)
x+=['    </bpmndi:BPMNPlane>','  </bpmndi:BPMNDiagram>','</bpmn:definitions>','']
open(sys.argv[1],'w').write('\n'.join(x))
