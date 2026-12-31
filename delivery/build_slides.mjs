import fs from 'node:fs/promises';
import {execFileSync} from 'node:child_process';
import path from 'node:path';
import {pathToFileURL,fileURLToPath} from 'node:url';
// 从本仓库的实测记录重建期末答辩稿，输出到独立目录，保留人工编辑的 PPTX。
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
const base=path.dirname(fileURLToPath(import.meta.url));
const build=path.join(root,'outputs','final-build','deck-'+Date.now());
const result=path.join(build,'result');
await fs.mkdir(result,{recursive:true});
const runtime=process.env.RUNTIME_NODE_MODULES;
const skill=process.env.SLIDES_SKILL_DIR;
const { Presentation, PresentationFile, FileBlob } = await import(pathToFileURL(path.join(runtime, '@oai/artifact-tool/dist/artifact_tool.mjs')).href);
const { defineLayoutSlot, fillLayoutSlot, addSlideNumber } = await import(pathToFileURL(path.join(skill,'container_tools/native_layout_slots.mjs')).href);
const { makeSpeakerNotesParagraphs, finalizePresentation } = await import(pathToFileURL(path.join(skill,'container_tools/artifact_tool_utils.mjs')).href);
const read=async(name)=>JSON.parse(await fs.readFile(path.join(root,'experiments',name),'utf8'));
const data=await read('course-test.json'), val=await read('validation-ablation.json'), follow=await read('course-v2-followup.json');
const evidence=await read('evidence-trace.json'), replay=await read('citation-replay.json');
const refs='https://github.com/Gloria-Isling/RAG-Knowledge-Base/blob/9d03e77ebde3de8cb4a2389064174e61f9591e0a/';
const ink='#142E45',teal='#006F73',grey='#465F70',white='#FFFFFF',light='#A3E7E0';
const family='Microsoft YaHei';
const deck=Presentation.create({slideSize:{width:1280,height:720}});
deck.theme.defaultFont=family;
const master=deck.masters.add('课程实验');
const layout=deck.layouts.add('期末答辩');
layout.setParentLayoutId(master.id);
const slot=(name,type,index,x,y,w,h,size,color,bold=false)=>defineLayoutSlot(layout,{name,type,index,position:{left:x,top:y,width:w,height:h},style:{typeface:family,fontSize:size+'pt',bold,color}});
const titleSlot=slot('Title','title',0,56,32,1170,70,32,ink,true);
const subSlot=slot('Subtitle','subtitle',1,57,106,1170,64,18,grey);
const sourceSlot=slot('Source','body',2,57,659,1100,36,10.5,grey);
addSlideNumber(master,{position:{left:1178,top:658,width:44,height:36},style:{typeface:family,fontSize:'11pt',color:grey}});
function checkHeading(v){if(/[.。]$/.test(v.trim()))throw new Error(v);}
function text(slide,name,value,x,y,w,h,size=18,color=ink,bold=false){
 if(['Title','Subtitle','Panel heading'].includes(name))checkHeading(value);
 const shape=slide.shapes.add({name,geometry:'textbox',position:{left:x,top:y,width:w,height:h},fill:'none',line:{style:'solid',fill:'none',width:0}});
 shape.text=value;
 shape.text.style={typeface:family,fontSize:size+'pt',color,bold,verticalAlignment:'top',insets:{left:0,right:0,top:0,bottom:0},wrap:'square',autoFit:'none'};
 return shape;
}
function notes(s,cues,sources){s.speakerNotes.text=makeSpeakerNotesParagraphs({cues,sources:sources.map(q=>q.startsWith('http')?q:refs+q)});}
function page(title,sub,foot,cues,sources){
 const s=deck.slides.add({layoutId:layout.id});s.background.fill=white;
 checkHeading(title);checkHeading(sub);fillLayoutSlot(s,titleSlot,title);fillLayoutSlot(s,subSlot,sub);fillLayoutSlot(s,sourceSlot,foot);
 notes(s,cues,sources);return s;
}
function table(s,rows,widths,x,y,height,focus=0,size=18,alignLeft=[0]){
 const w=widths.reduce((a,b)=>a+b,0);
 const table=s.tables.add({rows:rows.length,columns:rows[0].length,left:x,top:y,width:w,height:height*rows.length,columnWidths:widths,values:rows});
 for(let r=0;r<rows.length;r++){
  table.rows[r].height=height;
  for(let c=0;c<rows[r].length;c++){
   const cell=table.getCell(r,c);
   cell.fill=r===0?ink:(r===focus?'#D9F0EE':(r%2?'#F0F5F7':white));
   cell.text.style={typeface:family,fontSize:size+'pt',color:r===0?white:(r===focus?teal:ink),bold:r===0||r===focus,alignment:alignLeft.includes(c)?'left':'right',verticalAlignment:'middle'};
  }
 }
 table.borders.assign({style:'solid',fill:'#D2DEE4',width:0.5});
 return table;
}
const cover=deck.slides.add();cover.background.fill=ink;
const shot=await fs.readFile(path.join(base,'answer-demo.png'));
cover.images.add({blob:shot.buffer.slice(shot.byteOffset,shot.byteOffset+shot.byteLength),contentType:'image/png',fit:'cover',alt:'本地课程问答系统实测界面。检索到 demo-upload.txt 的文本后，Qwen 给出回答、来源位置和原句。',position:{left:496,top:0,width:784,height:720}});
text(cover,'Course','自然语言处理课程大作业',48,61,430,50,17,light,true);
text(cover,'Title','中文课程资料的\n混合检索问答系统',46,175,448,162,37,white,true);
text(cover,'Subtitle','检索增强生成（RAG）',49,358,432,61,21,light,true);
text(cover,'Example','演示提问\n每个文本块保留哪些信息？',48,469,437,110,20,white);
text(cover,'Occasion','Track B    系统演示    /    期末答辩',49,636,430,52,14,light);
notes(cover,[
 '我们做的是一个能给出原文出处的中文资料问答系统。RAG 是检索增强生成，先查资料，再把查到的内容交给语言模型。',
 '右边是本机实测。上传 demo-upload.txt 后，模型回答每个文本块都保留文件名和字符位置。编号 1 指向原句，0–155 是来源文本块的范围。',
 '换成问本校期末考试具体是哪一天，系统在这次演示中返回“资料不足，无法回答。”下面用教材实验检验这种行为是否稳定。'
],['app.py','delivery/demo-upload.txt','delivery/demo.mp4','https://arxiv.org/abs/2005.11401']);

let p=page('中文课程资料问答与原文核对','学生查阅多份课件时，需要知道答案来自哪段文字，也需要识别资料没有说明的内容',
 '实机录屏约 48 秒。自编资料 demo-upload.txt 与正式测试题分开。现场问答使用本机 Qwen3 4B。',[
 '先看左边这段演示资料。它写了每个文本块保留什么信息，没有给出考试日期。两道问题用同一份文件，方便大家直接核对。',
 '现在播放 OurTeam_Demo.mp4，时长约 48 秒。先看同一道题的四组检索结果，再看上传文件后的原文引用和拒答。',
 '录屏里只演示一次拒答，完整测试会用十二道资料外题，分别交给四种方法。'
],['delivery/demo.mp4','delivery/demo-upload.txt','answer.py','app.py']);
text(p,'Panel heading','演示资料中的原句',64,206,534,56,22,ink,true);
text(p,'Quotation','“为了方便核对，每个文本块都\n保留文件名和字符位置。”',64,292,552,133,24,teal,true);
text(p,'Location','demo-upload.txt\n第 1 个文本块，字符 0–155',64,481,528,106,17,grey);
text(p,'Panel heading','上传同一份文件，连续提问',664,206,548,59,22,ink,true);
text(p,'Question 1','每个文本块保留哪些信息？',664,292,542,62,20,ink,true);
text(p,'Answer 1','回答给出文件名和字符位置，\n下方的引用列出了原句。',664,359,544,104,18,ink);
text(p,'Question 2','本校期末考试具体是哪一天？',664,487,550,64,20,ink,true);
text(p,'Answer 2','系统返回“资料不足，无法回答。”',664,554,554,62,18,teal,true);

p=page('四种检索方法与生成器的输入','例题 bptt-03 询问保存中间梯度值的用途。标注原句是“存储的中间值会被重复使用，以避免重复计算”',
 '原版测试题 bptt-03，教材《通过时间反向传播》字符 5754–5774。表中只显示已保存的前十名。',[
 'PDF 按页读文字，TXT 和 Markdown 读正文。把教材切成能定位的小块后，BM25 查关键词，BGE 把问题和片段编码成向量，再由 FAISS 搜索相近片段。这两路各自独立检索，再把排名放在一起。',
 '原句在关键词结果里排第三，在向量检索前十块里没有出现。排名融合时，两个列表都排在前面的片段容易排到前面，这句落到第八。',
 '重排器将前 20 块分别与问题一起打分，把这段标注原句带回第 3 名。Qwen 只读前 5 块，因此这一步改变了它能看到的证据。',
 '这个案例追踪一段特定原文。教材中也可能有其他相近表述。系统自行实现切分、BM25、排名融合和引用校验，使用已有的 BGE 和 Qwen 模型。'
],['retrieve.py','answer.py','experiments/course-test.json','data/course/documents/bptt.txt','https://doi.org/10.1145/1571941.1572114']);
table(p,[['方法','处理方式','原句名次'],['B1  关键词','BM25 按词频和匹配情况打分','第 3 名'],['B2  向量','BGE 编码，FAISS 搜索相近片段','前十未见'],['H1  排名融合','用 RRF 融合排名，每路取 20 个片段','第 8 名'],['H2  融合后重排','给问题和前 20 个候选片段逐对打分','第 3 名']],[270,644,238],64,190,65,4,18,[0,1]);
text(p,'Rank boundary','Qwen 只读取前 5 个片段',64,549,1152,57,23,teal,true);
text(p,'Meaning','重排把原文从第 8 名提到第 3 名。模型读到了这句话，但这次回答没有通过引用检查。',64,603,1150,49,18,ink);

p=page('六组切分实验与验证集选参','24 章教材共 120 题，按章节划分为开发集 30 题、验证集 30 题和测试集 60 题',
 '《动手学深度学习》中文版（CC BY-SA 4.0）。原版验证集共 30 题，其中 24 道可答题参与证据排名统计。',[
 '我们用 AI 辅助起草 120 道题，96 道能在资料中找到依据，另外 24 道用来检查拒答。程序已定位引文，人工复核待完成。',
 '六组实验使用同一个融合检索器。边界优先会尝试在段落或句末停下，固定窗口按字符数切。所有方案的相邻块都重叠 40 个字符。',
 '先在验证集 24 道可答题上算前五块覆盖多少标注证据。三组达到 1.0000，再比较首条证据的排名。第 1 名得 1 分，第 2 名得一半，前十找不到计 0。',
 '固定 240 字符在这三组里首条证据平均倒数排名最高，因此冻结配置。边界优先 240 的倒数排名虽高，第一项指标较低。'
],['experiments/validation-ablation.json','experiments/frozen-config.json','data/course/README.md','docs/13-document-processing.md']);
let vals=[['切分策略','字符上限','块数','Recall@5','MRR@10']];
for(const run of val){
 const s=run.summary.hybrid;
 vals.push([run.chunking.strategy==='fixed'?'固定窗口':'边界优先',String(run.chunking.size),String(run.chunk_count),s.recall_at_5.toFixed(4),s.mrr_at_10.toFixed(4)]);
}
table(p,vals,[149,140,104,154,164],64,190,61,2,17);
text(p,'Panel heading','筛选规则',824,194,391,60,22,ink,true);
text(p,'Rule 1','固定使用 H1，先比较召回率。\n三组配置的前五个片段\n覆盖了全部标注证据。',824,260,388,125,18,ink);
text(p,'Rule 2','再比较首条证据的名次。\n这三组中，固定 240 字符的\n平均倒数排名最高。',824,391,388,156,18,ink);
text(p,'Choice','重叠 40 字符，共 385 块',824,553,397,67,19,teal,true);

p=page('原版测试中，重排把全部标注证据排进前五','48 道可答题用于计算检索指标。每题先算前五块覆盖几成标注，再对各题取平均',
 '原版测试。CPU 预热后每题测 3 次，取中位数，再汇总全部 60 题。检索耗时不含模型加载和生成。',[
 '第一项包括找全所有标注的题数。Recall@5 是每题证据覆盖比例的平均数，这次恰巧没有只找到一半的题。',
 '关键词检索已经找全 45 题。排名融合补回了其中漏掉的两题，却漏掉另外四题，所以总数变成 43。',
 '这五题的原句其实排在第八或第九名，重排全部提到了前三名。检索中位用时从 13.5 毫秒增加到约 2.08 秒。'
],['experiments/course-test.json','experiments/evidence-trace.json','evaluate.py','report/main.pdf']);
const methods=[['bm25','B1  关键词'],['dense','B2  向量'],['hybrid','H1  排名融合'],['rerank','H2  融合后重排']];
vals=[['方法','前五找全','Recall@5','MRR@10','检索中位耗时']];
for(const [key,label] of methods){
 const s=data.summary[key], t=evidence['原版'].summary[key];
 vals.push([label,t.full_at_5+' / 48',s.recall_at_5.toFixed(4),s.mrr_at_10.toFixed(4),s.retrieval_ms_median.toFixed(1)+' 毫秒']);
}
table(p,vals,[270,186,200,190,306],64,185,63,4,18);
text(p,'Findings','融合漏掉的 5 题，原句都排在第 8 或第 9 名',64,535,1152,58,22,teal,true);
text(p,'Rank change','重排把这 5 题的原句全部提到前三名。检索中位耗时从 13.5 毫秒增至约 2.08 秒。',64,597,1152,50,18);

p=page('重排找全 48 题的证据，22 题的摘录覆盖全部标注','引用检查验证编号和逐字摘录。再对照教材里的字符位置，才能知道摘录覆盖了哪些标注',
 '原版 48 道可答题。各列单位为题。作答通过与前五找全分别计数，只有通过检查的回答才有可核对的引用和摘录。',[
 '引用块是一整段来源，摘录是模型从中选出来的几句话。原文在这一块里，不一定就在模型摘出的部分里。',
 '看最后一行。重排的 48 题有 16 次引用检查失败。32 次通过中有 3 次没有引到包含全部标注的块，另有 7 次引对了块但摘录没有覆盖完整原句。',
 '按这个严格的位置标准，关键词检索有 28 题摘录找全。教材其他地方可能还有相同含义的说法，所以这里不能直接推算答对几道。'
],['trace_evidence.py','experiments/evidence-trace.json','docs/17-evidence-trace.md']);
vals=[['方法','前五找全','作答通过','引用块找全','摘录找全']];
for(const [key,label] of methods){
 const s=evidence['原版'].summary[key];
 vals.push([label,...[s.full_at_5,s.answered,s.in_cited_block,s.in_quote].map(String)]);
}
table(p,vals,[282,193,205,250,222],64,185,63,4,18);
text(p,'Detail','重排的 32 次作答通过检查，仍有 10 次摘录未覆盖全部标注',64,536,1152,58,22,teal,true);
text(p,'Breakdown','其中 3 次引用的文本块就没找全，另有 7 次引用块里有原句，实际摘录只覆盖了一部分或完全漏掉。',64,597,1160,52,17);

p=page('逐题复盘显示检索命中与引用检查的差异','原版 bptt-03 询问保留中间值的用途。页面同时展示标注、各路排名、模型输出和原文',
 '离线复盘的实际页面。读取已保存的回答和教材，切换方法或题库版本时不调用生成模型。',[
 '在左侧选择实验复盘、原版和 bptt-03。切换左侧的方法，可以展开同一道题的原文和保存结果。',
 '第三页看到的重排结果现在排第三，但这次输出没有通过引用校验，页面隐藏了回答。反过来，融合没有拿到这条标注，却通过了引用检查。',
 '检查通过只表示摘录能在指定来源里找到。这里要分清教材里的原话、模型真正引了哪句、那句是否回答了问题。'
],['delivery/review-demo.png','app.py','experiments/course-test.json','docs/17-evidence-trace.md']);
const review=await fs.readFile(path.join(base,'review-demo.png'));
p.images.add({blob:review.buffer.slice(review.byteOffset,review.byteOffset+review.byteLength),contentType:'image/png',fit:'contain',alt:'原版 bptt-03 实际复盘页面。四种方法的原句名次依次为 3、前十未见、8 和 3，重排回答因引用失败被隐藏。',position:{left:50,top:165,width:688,height:490}});
text(p,'Panel heading','原句进了前五块',775,198,440,54,21,ink,true);
text(p,'Example H2','重排把原句提到第 3 名。\n这次引用检查失败，\n系统没有展示回答。',775,266,443,130,18);
text(p,'Panel heading','原句在前五块之外',775,420,442,56,21,ink,true);
text(p,'Example H1','排名融合把原句排在第 8 名。\n这次回答通过了检查，\n但摘录没有覆盖这条标注。',775,489,454,137,18);

p=page('资料外提问与引用失败的复查结果','原版测试共 240 次生成，其中 146 次作答通过引用检查，36 次拒答，58 次未通过检查',
 '左侧为原版 12 道资料外题各运行 4 次的结果。右侧是另行重放的 58 次调用，原始分数保持不变。',[
 '左侧只看 12 道资料外题。四种方法加起来有 9 次通过检查却仍然作答。问作业规定的截断长度，模型引用了截断的定义，没能给出题目要求的数值。',
 '右侧是另一个实验。原来失败的 58 次没有保存被拦下的原始文本，我们用同一问题和同样的五个文本块各重跑一次，其中 5 次通过。',
 '对再次失败的 53 次，只在副本中还原唯一能定位的换行，有 21 次能通过。其中两次是资料外题，所以正式程序保留了逐字校验。'
],['experiments/course-test.json','experiments/citation-replay.json','docs/16-citation-replay.md','review_failures.py']);
text(p,'Panel heading','48 次资料外提问',64,190,529,65,22,ink,true);
text(p,'Outside counts','36 次拒答，9 次作答，3 次引用失败',64,270,569,64,18,teal,true);
text(p,'Absent question','“本课程作业强制规定的 BPTT\n截断长度是多少？”',64,365,537,117,19,ink,true);
text(p,'Absent answer','四种方法下模型都作答了。重排后引用\n的原文解释了截断操作，没给出数值。',64,515,555,104,17);
text(p,'Panel heading','58 次引用失败重放',673,190,542,65,22,ink,true);
const counts=replay.counts;
table(p,[['重新生成后的结果','次数'],['前五块均无该摘录',String(counts['前五块均无逐字匹配'])],['摘录在其他候选块',String(counts['原句在其他候选块'])],['重新生成后通过',String(counts['本次未复现'])]],[405,138],673,261,59,0,17,[0]);
text(p,'Line breaks','在副本中还原原文换行，另有 21 次\n能通过检查，其中 2 次来自资料外题。',673,517,539,100,17);

p=page('修订证据标注后，重排的召回率变为 0.9896','原版和修订版沿用同一批题号与检索设置。以 GloVe 全局计数问题为例，题面和排序都没变',
 '同一测试集复测。仅 glove-01 与 subword-01 两题有修订。59 个相同题面对应的 236 组前十名排序完全一致。',[
 '共有十道题调整，测试集涉及两道。这里展示其中只改了标注的 GloVe 题。',
 '新版要求同时找到全局共现计数，以及 GloVe 拟合全局统计数据的表述。重排后它们在第七和第三名。前五只能覆盖一条，所以这题得一半。',
 '其余 47 道可答题都找全。把 47 加上 0.5，再除以 48 得到 0.9896。这是同一套题的复测，不能相加当成两套测试。'
],['experiments/course-v2-followup.json','docs/15-version-comparison.md','experiments/evidence-trace.json']);
text(p,'Panel heading','修订版要求同时找到两条证据',64,200,758,66,22,ink,true);
const g=evidence['修订版'].records.find(r=>r.method==='rerank'&&r.id==='glove-01').spans;
table(p,[['标注内容','重排名次','前五可见'],['全局共现计数','第 '+g[0].rank+' 名','否'],['GloVe 拟合全局统计数据','第 '+g[1].rank+' 名','是']],[382,158,157],64,291,75,2,17);
text(p,'Glove result','这道题只找到了两条标注中的一条，得 0.5 分。',64,557,705,74,17.5,teal,true);
text(p,'Panel heading','48 道可答题的平均分',811,202,413,66,21,ink,true);
text(p,'Before','原版全部找全',811,296,398,53,18,grey);
text(p,'Old score','48 ÷ 48 = 1.0000',811,355,406,64,21,ink,true);
text(p,'After','修订版有一题得半分',811,468,415,56,18,grey);
text(p,'New score','47.5 ÷ 48 = '+follow.summary.rerank.recall_at_5.toFixed(4),811,532,411,73,21,teal,true);

p=page('成员分工与项目成果','按立项分工列出各模块的可核对结果，个人完成情况另见贡献说明',
 '分工取自立项书。项目使用开源模型和工具，Codex 辅助代码、题库初稿、核验及写作。',[
 '这页按照立项说明五个方向各自负责什么，也列出仓库中可以直接查看的结果。模型来自公开发布的版本。',
 '项目实现了文本切分、BM25、排名融合、引用校验和逐题评测，调用 BGE、FAISS、重排模型和 Qwen。个人贡献以独立说明中的实际记录为准。'
],['docs/12-review-and-contributions.md','docs/13-document-processing.md','report/main.pdf','data/course/README.md']);
table(p,[['立项成员','立项方向','对应模块的实测结果或功能'],
 ['Li Ranjing','教材处理、切分实验','24 章教材、6 组切分对照和证据位置检查'],
 ['Ma Haidong','BM25 关键词检索','原版前五块找全 45 道可答题的标注证据'],
 ['Wang Xinyi','BGE 向量检索','用 FAISS 检索向量，原版前五块找全 37 题'],
 ['Ma Siyuan','排名融合、重排与对照','重排把融合漏掉的 5 题提到前三名'],
 ['Li Haotian','问答、引用检查与界面','上传资料、生成与拒答、两版题库离线复盘']],[212,341,599],64,190,71,0,17,[0,1,2]);

p=page('检索结果、引用摘录与回答核对','系统支持现场问答和离线复盘，能从一道题追溯到教材文件、字符位置与模型摘录',
 '原版 48 道可答题。独立人工评分尚未开展。英文技术报告第 6–8 页给出逐题统计、复测和复现方法。',[
 '最后回到查资料这个任务。先看模型能读到的前五块，再看回答引用的那一段，最后判断这段原文能不能支持结论。',
 '在原版测试中，重排找全证据的题数最多，关键词检索的摘录完整覆盖标注的题数最多。',
 '如果要检查具体一题，可以从实验复盘打开来源。人工评分尚未开展，因此我们只报告程序能够验证的结果。'
],['report/main.pdf','experiments/evidence-trace.json','docs/17-evidence-trace.md']);
text(p,'Panel heading','检索阶段',64,219,332,66,22,ink,true);
text(p,'Retrieved','重排在前五块找全 48 题，关键词检索找全 45 题。',397,219,824,81,20);
text(p,'Panel heading','引用阶段',64,355,332,66,22,ink,true);
text(p,'Quoted','关键词检索有 28 题摘录覆盖全部标注，重排有 22 题。',397,355,824,87,20);
text(p,'Panel heading','回答核对',64,490,332,66,22,teal,true);
text(p,'Support','即使能找到逐字引文，也要核对原文是否回答了问题。\n资料外的作业要求正是一个例子。',397,490,820,134,20,teal,true);

const candidate=path.join(build,'candidate.pptx');
await(await PresentationFile.exportPptx(deck)).save(candidate);
// 归档前仅设置项目署名和标题，后续验证、导出均基于同一成品。
execFileSync(process.env.RUNTIME_PYTHON,['-c',`from zipfile import ZipFile
from pathlib import Path
import sys, io
from lxml import etree as ET
p=Path(sys.argv[1])
with ZipFile(io.BytesIO(p.read_bytes())) as source, ZipFile(p,'w') as result:
    for item in source.infolist():
        b=source.read(item.filename)
        if item.filename=='docProps/core.xml':
            xml=ET.fromstring(b)
            for tag,value in [('creator','OurTeam'),('lastModifiedBy','OurTeam'),('title','中文课程资料的混合检索问答系统')]:
                xml.xpath('//*[local-name()=$n]',n=tag)[0].text=value
            b=ET.tostring(xml,encoding='UTF-8',xml_declaration=True)
        result.writestr(item,b)`,candidate]);
const final=path.join(result,'OurTeam_Final_Slides.pptx');
await finalizePresentation({workspaceDir:build,candidatePath:candidate,finalPath:final,
 pythonExecutable:process.env.RUNTIME_PYTHON,
 integrityValidatorPath:path.join(skill,'container_tools/inspect_presentation_package_integrity.py'),
 layoutValidatorPath:path.join(skill,'container_tools/inspect_presentation_layout_geometry.py'),
 layoutArgs:['--expected-slide-size-emu','12192000,6858000','--validate-bullet-geometry',...[3,4,5,6,8,9,10].flatMap(n=>['--require-native-table-slide',String(n)])],
 requestedContentSlideCount:10,requiredNativeTableOwnerSlides:[3,4,5,6,8,9,10],requiredNativeChartOwnerSlides:[],
 fontPolicy:{basis:'design',families:[family]},verifyArtifactToolImport:true,receiptPath:path.join(build,path.basename(final)+'.validation.json')});
const reopened=await PresentationFile.importPptx(await FileBlob.load(final));
for (const [i,slide] of reopened.slides.items.entries()){
 const png=await reopened.export({slide,format:'png',scale:1});
 await fs.writeFile(path.join(build,'final-'+(i+1)+'.png'),new Uint8Array(await png.arrayBuffer()));
}
console.log(final);
