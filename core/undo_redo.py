"""
Undo/Redo system for address edits
"""
from typing import Any, Dict, List, Callable
from datetime import datetime


class UndoableAction:
    """Base class for undoable actions"""
    
    def __init__(self, name: str):
        self.name = name
        self.timestamp = datetime.now()
    
    def execute(self):
        """Execute the action"""
        raise NotImplementedError
    
    def undo(self):
        """Undo the action"""
        raise NotImplementedError
    
    def redo(self):
        """Redo the action"""
        self.execute()
    
    def get_description(self):
        """Get human-readable description"""
        return f"{self.name} ({self.timestamp.strftime('%H:%M:%S')})"


class PropertyChangeAction(UndoableAction):
    """Action for changing an object property"""
    
    def __init__(self, obj: Any, property_name: str, old_value: Any, new_value: Any):
        super().__init__(f"Change {property_name}")
        self.obj = obj
        self.property_name = property_name
        self.old_value = old_value
        self.new_value = new_value
    
    def execute(self):
        """Apply new value"""
        setattr(self.obj, self.property_name, self.new_value)
    
    def undo(self):
        """Revert to old value"""
        setattr(self.obj, self.property_name, self.old_value)
    
    def get_description(self):
        return f"Change {self.property_name} to {self.new_value}"


class DictValueChangeAction(UndoableAction):
    """Action for changing dictionary values"""
    
    def __init__(self, data_dict: Dict, key: str, old_value: Any, new_value: Any):
        super().__init__(f"Change {key}")
        self.data_dict = data_dict
        self.key = key
        self.old_value = old_value
        self.new_value = new_value
    
    def execute(self):
        """Apply new value"""
        self.data_dict[self.key] = self.new_value
    
    def undo(self):
        """Revert to old value"""
        self.data_dict[self.key] = self.old_value
    
    def get_description(self):
        return f"Change {self.key} to {self.new_value}"


class CustomAction(UndoableAction):
    """Custom action with custom undo/redo functions"""
    
    def __init__(self, name: str, execute_fn: Callable, undo_fn: Callable):
        super().__init__(name)
        self.execute_fn = execute_fn
        self.undo_fn = undo_fn
    
    def execute(self):
        """Execute custom function"""
        self.execute_fn()
    
    def undo(self):
        """Execute custom undo function"""
        self.undo_fn()


class CompoundAction(UndoableAction):
    """Action composed of multiple sub-actions"""
    
    def __init__(self, name: str):
        super().__init__(name)
        self.actions: List[UndoableAction] = []
    
    def add_action(self, action: UndoableAction):
        """Add sub-action"""
        self.actions.append(action)
    
    def execute(self):
        """Execute all sub-actions in order"""
        for action in self.actions:
            action.execute()
    
    def undo(self):
        """Undo all sub-actions in reverse order"""
        for action in reversed(self.actions):
            action.undo()


class UndoRedoStack:
    """Manages undo/redo operations"""
    
    def __init__(self, max_history=100):
        self.undo_stack: List[UndoableAction] = []
        self.redo_stack: List[UndoableAction] = []
        self.max_history = max_history
        self.on_change_callbacks: List[Callable] = []
    
    def do(self, action: UndoableAction):
        """Execute and record action"""
        action.execute()
        self.undo_stack.append(action)
        self.redo_stack.clear()
        
        # Limit history size
        if len(self.undo_stack) > self.max_history:
            self.undo_stack.pop(0)
        
        self._notify_change()
    
    def undo(self):
        """Undo last action"""
        if self.can_undo():
            action = self.undo_stack.pop()
            action.undo()
            self.redo_stack.append(action)
            self._notify_change()
            return action
        return None
    
    def redo(self):
        """Redo last undone action"""
        if self.can_redo():
            action = self.redo_stack.pop()
            action.redo()
            self.undo_stack.append(action)
            self._notify_change()
            return action
        return None
    
    def can_undo(self) -> bool:
        """Check if undo is available"""
        return len(self.undo_stack) > 0
    
    def can_redo(self) -> bool:
        """Check if redo is available"""
        return len(self.redo_stack) > 0
    
    def clear(self):
        """Clear history"""
        self.undo_stack.clear()
        self.redo_stack.clear()
        self._notify_change()
    
    def get_undo_description(self) -> str:
        """Get description of next undo action"""
        if self.can_undo():
            return self.undo_stack[-1].get_description()
        return "No undo available"
    
    def get_redo_description(self) -> str:
        """Get description of next redo action"""
        if self.can_redo():
            return self.redo_stack[-1].get_description()
        return "No redo available"
    
    def get_history(self, limit=50) -> List[str]:
        """Get list of recent actions"""
        actions = []
        for action in self.undo_stack[-limit:]:
            actions.append(action.get_description())
        return actions
    
    def on_change(self, callback: Callable):
        """Register callback for when history changes"""
        self.on_change_callbacks.append(callback)
    
    def _notify_change(self):
        """Notify callbacks of change"""
        for callback in self.on_change_callbacks:
            try:
                callback()
            except Exception:
                pass


class AddressEditTracker:
    """Track address edits specifically"""
    
    def __init__(self):
        self.undo_redo = UndoRedoStack()
        self.edit_log: List[Dict] = []
    
    def record_address_edit(self, address_id: str, field: str, old_value: Any, new_value: Any):
        """Record an address field edit"""
        action = DictValueChangeAction(
            {'value': old_value},
            'value',
            old_value,
            new_value
        )
        action.name = f"Edit {field} for address {address_id}"
        
        self.undo_redo.do(action)
        
        # Log edit
        edit_log_entry = {
            'address_id': address_id,
            'field': field,
            'old_value': old_value,
            'new_value': new_value,
            'timestamp': datetime.now()
        }
        self.edit_log.append(edit_log_entry)
    
    def record_batch_edits(self, edits: List[Dict]):
        """Record multiple edits as a single compound action"""
        compound = CompoundAction(f"Batch edit {len(edits)} addresses")
        
        for edit in edits:
            action = DictValueChangeAction(
                {'value': edit['old_value']},
                'value',
                edit['old_value'],
                edit['new_value']
            )
            compound.add_action(action)
            
            # Log
            self.edit_log.append({
                'address_id': edit['address_id'],
                'field': edit['field'],
                'old_value': edit['old_value'],
                'new_value': edit['new_value'],
                'timestamp': datetime.now()
            })
        
        self.undo_redo.do(compound)
    
    def get_edit_log(self, address_id: str = None) -> List[Dict]:
        """Get edit history"""
        if address_id:
            return [e for e in self.edit_log if e['address_id'] == address_id]
        return self.edit_log
    
    def export_edit_log(self, filepath: str):
        """Export edit log to CSV"""
        import csv
        with open(filepath, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=['address_id', 'field', 'old_value', 'new_value', 'timestamp'])
            writer.writeheader()
            for entry in self.edit_log:
                entry_copy = entry.copy()
                entry_copy['timestamp'] = entry_copy['timestamp'].isoformat()
                writer.writerow(entry_copy)
