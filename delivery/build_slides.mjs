// 本脚本只生成答辩材料，不属于 RAG 运行依赖。
// 需要 @oai/artifact-tool，并设置 RUNTIME_NODE_MODULES、RUNTIME_PYTHON 和 SLIDES_SKILL_DIR。
import fs from 'node:fs/promises';
import path from 'node:path';
import { pathToFileURL, fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const runtime = process.env.RUNTIME_NODE_MODULES;
const skill = process.env.SLIDES_SKILL_DIR;
if (!runtime || !skill) throw new Error('需要设置演示文稿工具运行路径，详见 delivery/README.md');
const { Presentation, PresentationFile, FileBlob } = await import(pathToFileURL(path.join(runtime, '@oai/artifact-tool/dist/artifact_tool.mjs')).href);
const { defineLayoutSlot, fillLayoutSlot, addSlideNumber } = await import(pathToFileURL(path.join(skill, 'container_tools/native_layout_slots.mjs')).href);
const { makeSpeakerNotesParagraphs, finalizePresentation } = await import(pathToFileURL(path.join(skill, 'container_tools/artifact_tool_utils.mjs')).href);
const data = JSON.parse(await fs.readFile(path.join(root, 'delivery/results-summary.json'), 'utf8'));
const build = path.join(root, 'outputs/slides');
await fs.mkdir(build, {recursive:true});
const family = 'Microsoft YaHei';
const ink = '#153047', teal = '#087F8C', muted = '#516373';
const deck = Presentation.create({slideSize:{width:1280,height:720}});
deck.theme.defaultFont=family;
const master = deck.masters.add('Body master');
const layout = deck.layouts.add('研究结果');
layout.setParentLayoutId(master.id);
const titleSlot = defineLayoutSlot(layout,{name:'Title',type:'title',index:0,position:{left:64,top:45,width:1152,height:62},style:{typeface:family,fontSize:'32pt',bold:true,color:ink}});
const subSlot = defineLayoutSlot(layout,{name:'Subtitle',type:'subtitle',index:1,position:{left:64,top:119,width:1152,height:58},style:{typeface:family,fontSize:'17pt',color:muted}});
const footSlot = defineLayoutSlot(layout,{name:'Source',type:'body',index:2,position:{left:64,top:659,width:1090,height:30},style:{typeface:family,fontSize:'10pt',color:muted}});
addSlideNumber(master,{position:{left:1170,top:657,width:40,height:30},style:{typeface:family,fontSize:'10pt',color:muted}});

function text(slide,name,value,x,y,w,h,size=22,color=ink,bold=false){
 const shape=slide.shapes.add({name,geometry:'textbox',position:{left:x,top:y,width:w,height:h},fill:'none',line:{style:'solid',fill:'none',width:0}});
 shape.text=value;shape.text.style={typeface:family,fontSize:`${size}pt`,color,bold,verticalAlignment:'top'};return shape;
}
function page(title,subtitle,source,cues){
 const slide=deck.slides.add({layoutId:layout.id});slide.background.fill='#FFFFFF';
 fillLayoutSlot(slide,titleSlot,title);fillLayoutSlot(slide,subSlot,subtitle);fillLayoutSlot(slide,footSlot,source);
 slide.speakerNotes.text=makeSpeakerNotesParagraphs({cues,sources:[source,'https://github.com/Gloria-Isling/RAG-Knowledge-Base']});
 return slide;
}
function table(slide,values,widths,top=205,rowHeight=66){
 const t=slide.tables.add({rows:values.length,columns:values[0].length,left:64,top,width:1152,height:rowHeight*values.length,columnWidths:widths,values});
 for(let r=0;r<values.length;r++){
  t.rows[r].height=rowHeight;
  for(let c=0;c<values[0].length;c++){
   const cell=t.getCell(r,c);cell.fill=r===0?ink:(r%2?'#F0F5F6':'#FFFFFF');
   cell.text.style={typeface:family,fontSize:'18pt',color:r===0?'#FFFFFF':ink,bold:r===0,alignment:c===0?'left':'right',verticalAlignment:'middle'};
  }
 }
 t.borders.assign({style:'solid',fill:'#D6E1E6',width:0.5});return t;
}
const cover=deck.slides.add();cover.background.fill=ink;
text(cover,'Title','中文课程资料问答',80,180,1120,100,48,'#FFFFFF',true);
text(cover,'Subtitle','一个可以查看原文证据的 RAG 实验',84,304,1100,70,26,'#C3E6E8');
text(cover,'Date','2026 年 12 月',84,493,600,40,18,'#FFFFFF');
text(cover,'Review status','工程与实验交付稿，人工标注复核待完成',84,560,1100,45,18,'#C3E6E8');
cover.speakerNotes.text=makeSpeakerNotesParagraphs({cues:['今天介绍一个课程资料问答系统。最先要理解的只有一件事：它先从资料中找证据，然后才让模型回答。接下来展示每一步、实际比较结果和仍不能保证的部分。'],sources:['项目立项与 experiments/course-test.json']});

let p=page('先查资料，再根据证据回答','RAG 把“查找”与“组织回答”分成两个可检查的步骤','来源：prepare.py、retrieve.py、answer.py',['把它想成开卷答题：检索器翻资料，生成模型读找到的段落。引用允许我们回到原文。模型并没有在这里重新接受训练。']);
const steps=[['课程资料','PDF / TXT / MD'],['切成文本块','保留文件和位置'],['检索证据','比较四种方法'],['组织回答','本机 Qwen'],['检查引用','展示或拦截']];
steps.forEach((v,i)=>{const x=64+i*234;const box=p.shapes.add({name:`步骤 ${i+1}`,geometry:'rect',position:{left:x,top:245,width:216,height:150},fill:i===2?teal:'#EAF2F5',line:{style:'solid',fill:'none',width:0}});box.text=v[0];box.text.style={typeface:family,fontSize:'22pt',bold:true,color:i===2?'#FFFFFF':ink,alignment:'center',verticalAlignment:'middle'};text(p,`说明 ${i+1}`,v[1],x,420,216,85,17,muted);});
text(p,'Boundary','检索到了相关文字，还不代表模型给出的结论一定正确',64,558,1152,50,22,teal,true);

p=page('四种方法只改变检索步骤','生成模型、提示词和每次提供的前 5 个片段保持一致','来源：retrieve.py，BGE 官方模型说明',['BM25 看关键词，BGE 看向量相似度。RRF 合并两份名次，重排序再精读前二十个候选。复杂的方法是否值得使用，需要看准确找证据的变化和额外时间。']);
table(p,[['方法','如何找证据','候选设置'],['B1  BM25','中文分词与词频匹配','直接排名'],['B2  BGE','语义向量与 FAISS','直接排名'],['H1  RRF','合并两路名次','每路 20 个'],['H2  重排序','对问题和片段成对打分','H1 前 20 个']], [230,612,310]);

p=page('120 道题按章节分开使用','24 章公开中文教材，96 道可回答题，24 道资料外问题','来源：data/course/manifest.json、questions.jsonl',['每一题都有参考答案，能回答的题还有原文位置。开发集用于排错，验证集决定切分大小，测试集最后运行。题目由 AI 起草，因此这里的数字不能替代人工审核。']);
table(p,[['划分','章节','可回答','不可回答'],['开发','6','24','6'],['验证','6','24','6'],['测试','12','48','12']], [402,250,250,250]);
text(p,'Annotation caveat','题库与证据经过自动检查，人工独立复核尚未完成',64,550,1152,60,22,teal,true);

p=page('验证集选定 240 字符固定窗口','先比较证据 Recall@5，再用 MRR@10 等规则打破平局','来源：experiments/validation-ablation.json、frozen-config.json',['Recall 衡量前五个结果覆盖了多少标注证据。MRR 更看重正确证据有没有排在前面。选择规则先写好，再看验证结果，不能拿测试集反复挑参数。']);
table(p,[['策略 / 字符','文本块数','Recall@5','MRR@10'],...data.ablation.map(r=>[`${r.chunking.strategy==='fixed'?'固定':'边界优先'} / ${r.chunking.size}`,String(r.chunk_count),r.summary.recall_at_5.toFixed(3),r.summary.mrr_at_10.toFixed(3)])],[402,250,250,250],195,58);

const methods=['bm25','dense','hybrid','rerank'];const labels=['B1 BM25','B2 BGE','H1 RRF','H2 重排序'];
p=page('测试集检索结果','48 道可回答题计算质量指标，全部 60 题计算预热后的延迟','来源：experiments/course-test.json',['同一份资料、同一批问题、同一种切分，只有检索方式改变。延迟是每题三次取中位数后再汇总，模型加载另记。这里衡量的是找证据，不是生成答案的正确率。']);
table(p,[['方法','Recall@5','MRR@10','P50 毫秒','P95 毫秒'],...methods.map((m,i)=>{const s=data.summary[m];return[labels[i],s.recall_at_5.toFixed(3),s.mrr_at_10.toFixed(3),s.retrieval_ms_median.toFixed(1),s.retrieval_ms_p95.toFixed(1)];})],[292,215,215,215,215]);
text(p,'Timing note','检索使用 CPU，模型加载不计入这里的查询时间',64,558,1152,55,20,muted);

p=page('引用检查通过仍需核对语义','失败输出与有效拒答分别计数，人工正确率暂不填写','来源：experiments/course-test.json',['输出可能引用了真实原文，但结论仍然不受原文支持。程序只能检查文字能否逐字找到。资料外问题的拒答率分母是十二，误拒答率的分母是四十八，不能混用。']);
table(p,[['方法','资料外拒答率','可答题误拒答率','失败 / 60'],...methods.map((m,i)=>{const s=data.summary[m];return[labels[i],`${(s.unanswerable_abstention_rate*100).toFixed(1)}%`,`${(s.answerable_false_abstention_rate*100).toFixed(1)}%`,String(s.generation_failure_count)];})],[292,280,330,250]);
text(p,'Human metrics','答案正确性与语义引用支持：待人工评分',64,558,1152,55,22,teal,true);

p=page('在界面中查看证据与回答','选择资料，输入问题，展开原文，再核对答案的引用','来源：项目实际 Streamlit 页面与 delivery/demo.mp4',['先演示默认资料，再切换四种方法。生成回答时注意引用的具体句子，最后输入资料没有的信息查看拒答。视频记录的是同一套代码的实际操作。']);
const shot=path.join(root,'delivery/ui-demo.png');
if (await fs.stat(shot).catch(()=>null)) {
 const bytes=await fs.readFile(shot);p.images.add({blob:bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.byteLength),contentType:'image/png',alt:'实际课程资料问答界面',fit:'contain',position:{left:64,top:190,width:840,height:440}});
}
text(p,'Run commands','启动\n.\\start.ps1 -Full\n\n检查\nuv run python -m\nunittest discover -s tests',930,217,286,310,18,ink);

p=page('下一步需要独立复核答案质量','当前产物能够运行、复现和检查，课堂结论仍有适用范围','来源：report/main.tex，docs/06-delivery-plan.md',['已经完成的是系统、可复现实验和交付材料。还要由小组确认的是题目是否可靠、答案是否真正正确以及个人贡献。公开教材规模小、存在概念重叠，不能把这些结果推广到所有课程文件。']);
text(p,'Left heading','本次已经交付',64,215,540,55,24,teal,true);
text(p,'Left body','四种检索与本机回答\n120 道题与逐题实验记录\n中文教程和可编辑报告\n自动检查与实际演示',64,292,540,240,23,ink);
text(p,'Right heading','后续由小组复核',680,215,536,55,24,teal,true);
text(p,'Right body','题目和参考证据的完整性\n答案正确性与语义引用支持\n作者信息和个人实际贡献\n更大规模、更多课程的适用性',680,292,536,240,23,ink);

for (const [i, slide] of deck.slides.items.entries()) {
 const png=await deck.export({slide,format:'png',scale:1});
 await fs.writeFile(path.join(build,`slide-${i+1}.png`),new Uint8Array(await png.arrayBuffer()));
}
const candidate=path.join(build,'candidate.pptx');await(await PresentationFile.exportPptx(deck)).save(candidate);
const final=path.join(root,'delivery',process.env.PPTX_NAME || 'rag-presentation.pptx');
await finalizePresentation({workspaceDir:root,candidatePath:candidate,finalPath:final,
 pythonExecutable:process.env.RUNTIME_PYTHON,
 integrityValidatorPath:path.join(skill,'container_tools/inspect_presentation_package_integrity.py'),
 layoutValidatorPath:path.join(skill,'container_tools/inspect_presentation_layout_geometry.py'),
 layoutArgs:['--expected-slide-size-emu','12192000,6858000','--validate-bullet-geometry',
   ...[3,4,5,6,7].flatMap(n=>['--require-native-table-slide',String(n)])],
 requestedContentSlideCount:8,requiredNativeTableOwnerSlides:[3,4,5,6,7],requiredNativeChartOwnerSlides:[],
 fontPolicy:{basis:'design',families:[family]},verifyArtifactToolImport:true,
 receiptPath:path.join(build,path.basename(final)+'.validation.json')});
// 重新打开已保存文件，再渲染每一页，检查导出后的实际内容。
const reopened=await PresentationFile.importPptx(await FileBlob.load(final));
for (const [i, slide] of reopened.slides.items.entries()) {
 const png=await reopened.export({slide,format:'png',scale:1});
 await fs.writeFile(path.join(build,`final-${i+1}.png`),new Uint8Array(await png.arrayBuffer()));
}
console.log(final);
