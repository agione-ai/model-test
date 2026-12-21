"""Strategy-first workbook projection. The ledger remains the authoritative evidence."""
from collections import Counter
import os
from xml.etree import ElementTree
from zipfile import ZipFile

import xlsxwriter

from .schema import MEMBERS, STRATEGIES

LABELS = dict(zip('ABC',MEMBERS))
COLORS = {'PASS':('#E8F4EE','#20583C'), 'FAIL':('#FBE9E8','#902E28'),
          'BLOCKED':('#FFF1D8','#775518'), 'NOT_RUN':('#EDF0F3','#435164')}
COVERAGE = {
    'price':'验证低价格权重是否优先，不验证账单金额。',
    'success':'健康请求只验证连通；故障对照才验证成功率偏好。',
    'experience':'基线为 SSE 冒烟；专项验证均衡预热后选快模型。',
    'random':'验证加权命中方向，不验证精确概率。',
    'round-robin':'验证串行请求的轮转和分布，不验证多实例游标一致性。',
}


def strategy_summaries(report):
    result = []
    fatal = [r for r in report.rows if not r.get('strategy') and r['stage']=='执行' and r['status'] in ('BLOCKED','FAIL')]
    for slug,number,name in STRATEGIES:
        rows = [r for r in report.rows if r.get('strategy')==slug]
        verdicts = [r for r in rows if r.get('kind')=='verdict']
        status_set = {r['status'] for r in verdicts} | {r['status'] for r in rows if r['status']=='FAIL'}
        if status_set:
            status = next(key for key in ('FAIL','BLOCKED','PASS','NOT_RUN') if key in status_set)
            # 一个已执行专项包含未通过或阻塞断言时，不能被其他场景的通过掩盖。
        elif fatal and report.strategy_run:
            status = 'BLOCKED'
        else:
            status = 'NOT_RUN'
        calls = [r for r in rows if r.get('kind')=='call' and r.get('primary') is True]
        counts = Counter(r.get('candidate') for r in calls if r['status']=='PASS')
        hits = {k:counts[k] for k in 'ABC'}
        if verdicts:
            latest = next((r for r in verdicts if r['status']==status),verdicts[0])
            note = latest['detail']
            if len(verdicts)>1:
                c = Counter(r['status'] for r in verdicts)
                note = f'专项断言：{c["PASS"]} 通过 / {c["FAIL"]} 未通过 / {c["BLOCKED"]} 阻塞。' + (f' {note}' if status=='BLOCKED' else '')
        elif fatal and report.strategy_run:
            note = '前置检查未通过，见「基础检查」。'
        else:
            note = '本轮未执行该策略。'
        result.append(dict(slug=slug,number=number,name=name,status=status,attempts=len(calls),hits=hits,
                           unconfirmed=len(calls)-sum(hits.values()),coverage=COVERAGE[slug],note=note))
    return result


class Layout:
    def __init__(self, book):
        book.formats[0].set_font_name('Helvetica Neue')
        def fmt(**style):
            return book.add_format({'font_name':'Helvetica Neue','font_size':10,'valign':'vcenter',**style})
        self.header = fmt(bold=True,bg_color='#F2F2F2',align='center',text_wrap=True,font_color='#23354B')
        self.title = book.add_format(dict(font_name='Helvetica Neue',font_size=14,bold=True,font_color='#23354B',
                                          bottom=1,bottom_color='#CBD5E1'))
        self.text = fmt(font_color='#23354B')
        self.wrap = fmt(font_color='#23354B',text_wrap=True)
        self.tech = fmt(font_color='#435164',font_size=10,italic=True)
        self.number = fmt(num_format='#,##0',align='right')
        self.datetime = fmt(num_format='yyyy-mm-dd hh:mm:ss')
        self.link = fmt(font_color='#245B92',underline=1)
        self.status = {k:fmt(bg_color=bg,font_color=fg,bold=True,align='center') for k,(bg,fg) in COLORS.items()}

    def frame(self,sheet,title,widths):
        sheet.hide_gridlines(2)
        sheet.set_column(0,0,2)
        sheet.set_landscape()
        sheet.set_margins(0.25,0.25,0.25,0.25)
        sheet.fit_to_pages(1,0)
        sheet.write(1,1,title,self.title)
        sheet.write(1,0,'x',self.tech)
        for col,width in enumerate(widths,1):
            sheet.set_column(col,col,width)
            if col>1:
                sheet.write_blank(1,col,None,self.title)
        sheet.write(2,1,sheet.name,self.tech)
        sheet.set_row(1,22)


def write_summary(sheet, detail_ends, report, summaries, layout):
    layout.frame(sheet,'聚合策略执行总览',(15,15,12,12,12,12,13,45,46))
    sheet.write_row(4,1,['运行 ID',report.run_id],layout.text)
    sheet.write(5,1,'运行时间',layout.text)
    sheet.write_datetime(5,2,report.started.replace(tzinfo=None),layout.datetime)
    sheet.write(5,4,'Asia/Shanghai',layout.tech)
    sheet.write_row(7,1,['路由策略','结论','主测请求','A 命中','B 命中','C 命中','失败/未确认','覆盖范围','本轮说明'],layout.header)
    sheet.set_row(7,26)
    for r,info in enumerate(summaries,8):
        name,status = info['name'],info['status']
        end = detail_ends[info['slug']]
        sheet.set_row(r,44)
        sheet.write_url(r,1,f"internal:'{name}'!B2",layout.link,string=name)
        sheet.write(r,2,status,layout.status[status])
        scope = f"'{name}'!L7:L{end}"
        result = f"'{name}'!E7:E{end}"
        route = f"'{name}'!G7:G{end}"
        sheet.write_formula(r,3,f'=COUNTIF({scope},"主测")',layout.number,info['attempts'])
        for col,key in enumerate('ABC',4):
            sheet.write_formula(r,col,f'=COUNTIFS({scope},"主测",{result},"PASS",{route},"{key}")',
                                layout.number,info['hits'][key])
        sheet.write_formula(r,7,f'=D{r+1}-SUM(E{r+1}:G{r+1})',layout.number,info['unconfirmed'])
        sheet.write(r,8,info['coverage'],layout.wrap)
        sheet.write(r,9,info['note'],layout.wrap)
    sheet.write(14,1,'候选映射',layout.text)
    for col,(label,(code,model)) in enumerate(LABELS.items()):
        platform = f'{report.namespace}-{code}' if report.namespace else f'Mock {code}'
        sheet.write(15+col,1,label,layout.text)
        sheet.write(15+col,2,platform,layout.text)
        sheet.write(15+col,8,model,layout.text)
    sheet.write(19,1,'统计口径',layout.text)
    sheet.write(19,8,'只统计主测的成功最终命中，不含预热、故障注入与内部换线次数。另行在策略页查看。',layout.wrap)
    sheet.set_row(19,31)
    sheet.write_url(20,1,"internal:'基础检查'!B2",layout.link,string='基础检查')
    actions = Counter(r['detail'].partition(' ')[0] for r in report.rows)
    sheet.write(20,8,f'资源创建 {actions["CREATED"]}；已复用 {actions["SKIPPED_EXISTING"]}。',layout.text)


def write_details(sheet,name,rows,report,layout):
    layout.frame(sheet,'调用明细 / '+name,(19,29,51,14,10,12,36,15,15,15,13,70))
    sheet.write_url(4,1,"internal:'策略总览'!B2",layout.link,string='返回策略总览')
    sheet.write_row(5,1,['阶段','调用 / 断言','请求模型','结果','HTTP','命中','实际子模型','首内容 (ms)',
                          '总耗时 (ms)','输出 tokens','样本类别','证据'],layout.header)
    sheet.set_row(5,24)
    sheet.freeze_panes(6,3)
    sheet.repeat_rows(0,5)
    # Excel 的筛选和统计使用相同的稳定列，准备或未执行记录不写入主测类别。
    for ir,row in enumerate(rows,6):
        call = row.get('kind')=='call'
        candidate = row.get('candidate') or ''
        member = LABELS.get(candidate)
        hit_model = f'{report.namespace}-{member[0]}' if member and report.namespace else member[1] if member else ''
        sheet.set_row(ir,33)
        sheet.write_row(ir,1,[row['stage'],row['case'],row.get('model','')],layout.wrap)
        sheet.write(ir,4,row['status'],layout.status[row['status']])
        if row.get('http') is not None:
            sheet.write_number(ir,5,row['http'],layout.number)
        sheet.write_row(ir,6,[candidate,hit_model],layout.text)
        for col,key in enumerate(('ttft','elapsed','tokens'),8):
            if row.get(key) is not None:
                sheet.write_number(ir,col,row[key],layout.number)
        sheet.write(ir,11,'主测' if call and row.get('primary') is True else '辅助' if call else '',layout.text)
        sheet.write_string(ir,12,row['detail'],layout.wrap)
    if not rows:
        sheet.write(6,1,'无明细',layout.text)
        sheet.write(6,12,'本轮没有该策略请求或检查记录。',layout.wrap)
    last = max(7,len(rows)+6)
    sheet.autofilter(5,1,last-1,12)
    return last


def write_xlsx(path,report,summaries):
    pending = path.with_suffix('.tmp.xlsx')
    with xlsxwriter.Workbook(str(pending),{'strings_to_formulas':False,'strings_to_urls':False}) as book:
        layout = Layout(book)
        summary = book.add_worksheet('策略总览')
        ends = {}
        for info in summaries:
            name,slug = info['name'],info['slug']
            rows = [r for r in report.rows if r.get('strategy')==slug]
            ends[slug] = write_details(book.add_worksheet(name),name,rows,report,layout)
        write_details(book.add_worksheet('基础检查'),'基础检查',[r for r in report.rows if not r.get('strategy')],report,layout)
        write_summary(summary,ends,report,summaries,layout)
    with ZipFile(pending) as archive:
        if archive.testzip() is not None:
            raise OSError('Invalid Excel ZIP.')
        verify_summary(archive,summaries)
    os.replace(pending,path)


def verify_summary(archive,summaries):
    ns = {'s':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
    tree = ElementTree.fromstring(archive.read('xl/worksheets/sheet1.xml'))
    for row,info in enumerate(summaries,9):
        for col,expected in zip('DEFGH',(info['attempts'],*(info['hits'][k] for k in 'ABC'),info['unconfirmed'])):
            node = tree.find(f".//s:c[@r='{col}{row}']/s:v",ns)
            if node is None or node.text!=str(expected):
                raise OSError('Saved Excel strategy counts do not match the run ledger.')
