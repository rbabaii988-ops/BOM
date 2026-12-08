import asyncio
from textual.widgets import Input, Button, DataTable
from textual.events import Click
from rich.style import Style
from bom.tui import BomApp, PartTable
from bom.workspace import RowContext
from bom import api

def test_compact_navigation_resize_and_status(tmp_path,monkeypatch):
 monkeypatch.setenv('BOM_DATABASE',str(tmp_path/'db')); pid=api.bom_project_add('Plant')['data']['id']; api.bom_project_start(pid)
 async def run():
  app=BomApp()
  async with app.run_test(size=(140,45)) as pilot:
   assert len(app.query('#toolbar Button'))==7; assert 'Plant' in str(app.query_one('#statusbar').render())
   app.resize_sidebar(7); assert app.sidebar_width==36
   await app.show_category('Materials'); assert app.sidebar_width==36; assert app.query_one('#nav-2',Button).has_class('active')
   await pilot.press('f6'); await pilot.pause(); assert app.sidebar_hidden
   await pilot.press('f7'); await pilot.pause(); assert not app.sidebar_hidden and app.sidebar_width==36
 asyncio.run(run())

def test_grid_filter_sort_mark_copy_and_context(tmp_path,monkeypatch):
 monkeypatch.setenv('BOM_DATABASE',str(tmp_path/'db')); pid=api.bom_project_add('Plant')['data']['id']; api.bom_project_start(pid)
 for n in (10,2): assert api.bom_part_add({'part_id':f'R-{n:03}','description':f'bar {n}','material':'steel','grade':'G','type':'R','quantity':n,'dimensions':{'diameter':10,'length':1000}},pid)['success']
 async def run():
  app=BomApp()
  async with app.run_test(size=(170,55)) as pilot:
   await app.show_category('Parts'); app.render_result(api.bom_part_list(pid)); table=app.query_one('#table',DataTable)
   app._sort_key='quantity'; app._sort_reverse=False; app.populate_table(); assert app._table_rows[0]['quantity']==2
   f=app.query_one('#grid-filter',Input); f.value='bar 10'; await pilot.pause(); assert len(app._table_rows)==1 and app._table_rows[0]['part_id']=='R-010'
   table.focus(); await pilot.press('space'); await pilot.pause(); assert len(app._marked)==1
   copied=[]; app.copy_to_clipboard=lambda text:copied.append(text); app.action_copy_row(); assert 'R-010' in copied[0] and '\t' in copied[0]
   event=Click(table,x=3,y=2,delta_x=0,delta_y=0,button=3,shift=False,meta=False,ctrl=False,style=Style(meta={'row':0,'column':0}),chain=1)
   await table._on_click(event); await pilot.pause(); assert isinstance(app.screen,RowContext); await pilot.press('escape')
 asyncio.run(run())

def test_command_history(tmp_path,monkeypatch):
 monkeypatch.setenv('BOM_DATABASE',str(tmp_path/'db'))
 async def run():
  app=BomApp()
  async with app.run_test(size=(140,45)) as pilot:
   cmd=app.query_one('#command',Input); cmd.focus(); cmd.value='help'; await pilot.press('enter'); await pilot.pause(); cmd.focus(); cmd.value='types'; await pilot.press('enter'); await pilot.pause(); cmd.focus(); await pilot.press('up'); await pilot.pause(); assert cmd.value=='types'; await pilot.press('up'); await pilot.pause(); assert cmd.value=='help'; await pilot.press('down'); await pilot.pause(); assert cmd.value=='types'
 asyncio.run(run())

def test_invalid_part_keeps_edits_and_cancel_requires_confirmation(tmp_path,monkeypatch):
 from bom.screens import PartForm, Confirm
 from textual.widgets import Select
 monkeypatch.setenv('BOM_DATABASE',str(tmp_path/'db')); pid=api.bom_project_add('P')['data']['id']; api.bom_project_start(pid)
 async def run():
  app=BomApp()
  async with app.run_test(size=(170,60)) as pilot:
   await app.show_category('Parts'); app.open_part_form(); await pilot.pause(); form=app.screen; assert isinstance(form,PartForm)
   form.query_one('#type',Select).value='R'; await pilot.pause()
   for key,value in {'description':'x','material':'steel','grade':'G','quantity':'2'}.items(): form.query_one('#p-'+key,Input).value=value
   form.query_one('#dim-diameter',Input).value='-1'; form.query_one('#dim-length',Input).value='1000'; await pilot.click('#save-part'); await pilot.pause()
   assert app.screen is form and form.query_one('#dim-diameter',Input).value=='-1' and not api.bom_part_list(pid)['data']
   await pilot.press('escape'); await pilot.pause(); assert isinstance(app.screen,Confirm); await pilot.click('#no'); await pilot.pause(); assert app.screen is form and form.query_one('#dim-diameter',Input).value=='-1'
 asyncio.run(run())

def test_column_sort_resize_reorder_and_small_terminal(tmp_path,monkeypatch):
 monkeypatch.setenv('BOM_DATABASE',str(tmp_path/'db')); pid=api.bom_project_add('P')['data']['id']; api.bom_project_start(pid)
 for n in (4,1): api.bom_part_add({'part_id':f'p{n}','description':'x','material':'steel','grade':'G','type':'R','quantity':n,'dimensions':{'diameter':10,'length':1000}},pid)
 async def run():
  app=BomApp()
  async with app.run_test(size=(80,24)) as pilot:
   await app.show_category('Parts'); assert app._all_table_rows and app.query_one('#toolbar')
   app._selected_column='quantity'; old=app._column_order.index('quantity'); app.move_column(-1); assert app._column_order.index('quantity')==old-1
   app.change_column_width(2); assert app._column_widths['quantity']>0
   app.action_toggle_raw(); assert app.query_one('#output').styles.display=='block'
   app.action_toggle_raw(); assert app.query_one('#table').styles.display=='block'
 asyncio.run(run())

def test_header_sort_event(tmp_path,monkeypatch):
 from textual.widgets import DataTable
 from rich.text import Text
 monkeypatch.setenv('BOM_DATABASE',str(tmp_path/'db')); pid=api.bom_project_add('P')['data']['id']; api.bom_project_start(pid)
 for n in (10,2): api.bom_part_add({'part_id':str(n),'description':'x','material':'steel','grade':'G','type':'R','quantity':n,'dimensions':{'diameter':10,'length':1000}},pid)
 async def run():
  app=BomApp()
  async with app.run_test(size=(120,40)):
   await app.show_category('Parts'); table=app.query_one('#table',DataTable); col=next(c for c in table.ordered_columns if c.key.value=='quantity'); event=DataTable.HeaderSelected(table,col.key,0,Text('quantity')); app.on_data_table_header_selected(event); assert [r['quantity'] for r in app._table_rows]==[2,10]; app.on_data_table_header_selected(event); assert [r['quantity'] for r in app._table_rows]==[10,2]
 asyncio.run(run())
