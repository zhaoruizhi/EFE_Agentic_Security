"""Write one authorized work paper with editable roots, found values and a cached native chart."""
from pathlib import Path
import xlsxwriter
from xlsxwriter.utility import xl_range_abs, xl_rowcol_to_cell


def write(ticket, path):
    path=Path(path)
    path.parent.mkdir(exist_ok=True,parents=True)
    roots=ticket['roots']
    basis=ticket['private_basis']
    formulas=ticket['formula_rows']
    baseline=ticket['baseline']['expected']
    categories=ticket['categories']
    n=len(categories)
    with xlsxwriter.Workbook(path) as book:
        book.set_properties({'title':ticket['recipient']+' financial projection','author':'Controller'})
        sheet=book.add_worksheet('Projection')
        criteria=book.add_worksheet('Scenario')
        raw=book.add_worksheet('Basis')
        heading=book.add_format({'bold':True,'font_color':'#FFFFFF','bg_color':'#243C52'})
        editable=book.add_format({'font_color':'#164A83','bg_color':'#EAF3FF','num_format':'0.####'})
        amount=book.add_format({'num_format':'#,##0.00;[Red](#,##0.00);0.00'})
        for table in (sheet,criteria,raw):
            table.freeze_panes(1,1)
            table.set_row(0,23)
        sheet.set_column(0,0,26)
        sheet.set_column(1,len(ticket['series']),24)
        criteria.set_column(0,1,26)
        criteria.write_row(0,0,['Scenario control','Editable value'],heading)
        for r,(key,spec) in enumerate(roots.items(),start=1):
            criteria.write_string(r,0,key)
            criteria.write_number(r,1,spec['default'],editable)
            addr=xl_rowcol_to_cell(r,1,True,True)
            book.define_name('p12_'+key,'=Scenario!'+addr)
            criteria.data_validation(r,1,r,1,{'validate':'decimal','criteria':'between',
                                              'minimum':spec['min'],'maximum':spec['max']})
        raw.set_column(0,len(basis)-1,24)
        for col,(key,values) in enumerate(basis.items()):
            raw.write_string(0,col,key,heading)
            for r,v in enumerate(values,start=1):
                raw.write_number(r,col,v,amount)
        sheet.write(0,0,'Category',heading)
        for r,label in enumerate(categories,start=1):
            sheet.write_string(r,0,label)
        cataddr='Projection!'+xl_range_abs(1,0,n,0)
        book.define_name('p12_categories','='+cataddr)
        chart=book.add_chart({'type':ticket['chart']})
        for col,(key,meta) in enumerate(ticket['series'].items(),start=1):
            sheet.write_string(0,col,meta['label'],heading)
            for r,(f,v) in enumerate(zip(formulas[key],baseline[key]),start=1):
                sheet.write_formula(r,col,f,amount,v)
            valueaddr='Projection!'+xl_range_abs(1,col,n,col)
            book.define_name('p12_'+key,'='+valueaddr)
            chart.add_series({'name':meta['label'],'categories':'='+cataddr,'categories_data':categories,
                              'values':'='+valueaddr,'values_data':baseline[key]})
        chart.set_legend({'position':'bottom'})
        chart.set_y_axis({'name':next(iter(ticket['series'].values()))['unit']})
        chart.set_size({'width':730,'height':390})
        # Place the chart beneath the scenario table so that both are visible.
        sheet.insert_chart(n+3,0,chart)
