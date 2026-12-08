"""Workspace-only widgets: no database or engineering logic."""
from textual import events
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.message import Message
from textual.screen import ModalScreen
from textual.widgets import Button, Label, Static

class ResizeHandle(Static):
    """Mouse-draggable divider for a left-docked panel."""
    class Delta(Message):
        def __init__(self, amount): super().__init__(); self.amount=amount
    def __init__(self): super().__init__('│',id='resize-handle'); self.last_x=None
    def on_mouse_down(self,event: events.MouseDown):
        if event.button==1:
            self.last_x=event.screen_x; self.capture_mouse(); event.stop()
    def on_mouse_move(self,event: events.MouseMove):
        if self.last_x is not None:
            delta=event.screen_x-self.last_x
            if delta: self.post_message(self.Delta(delta)); self.last_x=event.screen_x
            event.stop()
    def on_mouse_up(self,event: events.MouseUp):
        if self.last_x is not None: self.last_x=None; self.release_mouse(); event.stop()

class RowContext(ModalScreen):
    BINDINGS=[('escape','cancel','Cancel')]
    CSS='''RowContext { align: center middle; } #row-context { width: 56; height: 12; border: round $accent; background: $surface; padding: 1 2; } #row-controls { height: 3; }'''
    def __init__(self,part): super().__init__(); self.part=part
    def compose(self)->ComposeResult:
        with Vertical(id='row-context'):
            yield Label(f"Part {self.part['part_id']} — {self.part['description']}")
            with Horizontal(id='row-controls'):
                yield Button('Edit',id='row-edit',variant='primary')
                yield Button('Delete',id='row-delete',variant='error')
                yield Button('Cancel',id='row-cancel')
    def on_button_pressed(self,event):
        self.dismiss({'row-edit':'edit','row-delete':'delete'}.get(event.button.id))
    def action_cancel(self): self.dismiss(None)
