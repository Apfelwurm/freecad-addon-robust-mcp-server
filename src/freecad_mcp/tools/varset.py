"""VarSet tools for FreeCAD Robust MCP Server.

This module provides tools for the Std_VarSet feature (available since
FreeCAD 1.0), enabling parametric design through named variables that can
be referenced in expressions throughout the document.
"""

from collections.abc import Awaitable, Callable
from typing import Any


def register_varset_tools(mcp: Any, get_bridge: Callable[[], Awaitable[Any]]) -> None:
    """Register VarSet-related tools with the Robust MCP Server.

    Registers tools for creating and managing FreeCAD VarSets (variable sets),
    enabling parametric design through named variables that can drive model
    dimensions via expressions (e.g., ``VarSet.Length``).

    VarSet requires FreeCAD 1.0 or later.

    Args:
        mcp: The FastMCP (Robust MCP Server) instance.
        get_bridge: Async function to get the active bridge.

    Returns:
        None. Tools are registered as side effect on the mcp instance.

    Raises:
        TypeError: If mcp does not have a tool() decorator method.
        TypeError: If get_bridge is not callable.

    Example:
        Register VarSet tools with an MCP server::

            from freecad_mcp.tools.varset import register_varset_tools

            register_varset_tools(mcp, get_bridge)
            # Now varset_create, varset_add_variable, etc. are available
    """

    @mcp.tool()
    async def varset_create(
        name: str | None = None,
        doc_name: str | None = None,
    ) -> dict[str, Any]:
        """Create a new VarSet (variable set) object.

        A VarSet stores named variables that can be referenced in expressions
        throughout the document using the syntax ``VarSet.VariableName``.
        Requires FreeCAD 1.0 or later.

        Args:
            name: VarSet object name. Defaults to "VarSet" if None.
            doc_name: Target document. Uses active document if None.

        Returns:
            Dictionary with created VarSet information:
                - name: VarSet object name
                - label: VarSet label
                - type_id: Object type ("Std::VarSet")

        Raises:
            ValueError: If no document is found and cannot be created.
            ValueError: If FreeCAD version is older than 1.0 (no Std::VarSet).
            ValueError: If creating the VarSet fails.

        Example:
            Create a VarSet for storing part parameters::

                result = await varset_create(name="Parameters")
                # Returns {"name": "Parameters", "label": "Parameters",
                #          "type_id": "Std::VarSet"}
        """
        bridge = await get_bridge()

        code = f"""
doc = FreeCAD.ActiveDocument if {doc_name!r} is None else FreeCAD.getDocument({doc_name!r})
if doc is None:
    doc = FreeCAD.newDocument("Unnamed")

varset_name = {name!r} or "VarSet"

# Wrap in transaction for undo support
doc.openTransaction("Create VarSet")
try:
    vs = doc.addObject("Std::VarSet", varset_name)
    doc.recompute()
    doc.commitTransaction()

    _result_ = {{
        "name": vs.Name,
        "label": vs.Label,
        "type_id": vs.TypeId,
    }}
except Exception as _txn_err:
    doc.abortTransaction()
    raise _txn_err
"""
        result = await bridge.execute_python(code)
        if result.success and result.result:
            return result.result
        raise ValueError(result.error_traceback or "Failed to create VarSet")

    @mcp.tool()
    async def varset_add_variable(
        varset_name: str,
        var_name: str,
        var_type: str = "Float",
        value: str | int | float | bool | None = None,
        group: str = "Variables",
        description: str = "",
        doc_name: str | None = None,
    ) -> dict[str, Any]:
        """Add a variable to an existing VarSet.

        Variables added to a VarSet are accessible in expressions as
        ``VarSetName.VariableName``. Supported types are Float, Integer,
        Bool, String, Length, and Angle.

        Args:
            varset_name: Name of the VarSet object.
            var_name: Variable name (must be a valid Python identifier with
                no spaces, e.g., "Length", "WallThickness").
            var_type: Property type. One of:
                - "Float" - floating-point number (default)
                - "Integer" - integer number
                - "Bool" - boolean (True/False)
                - "String" - text string
                - "Length" - length with unit support (mm)
                - "Angle" - angle with unit support (degrees)
            value: Initial value for the variable. Optional; uses the type
                default if None.
            group: Property group label shown in the Properties panel.
                Defaults to "Variables".
            description: Human-readable description for the variable. Shown
                as a tooltip in the Properties panel.
            doc_name: Document containing the VarSet. Uses active if None.

        Returns:
            Dictionary with variable information:
                - varset_name: VarSet object name
                - var_name: Variable name
                - var_type: Property type string (e.g., "App::PropertyFloat")
                - value: Current value of the variable
                - group: Property group

        Raises:
            ValueError: If no document is found.
            ValueError: If the VarSet object is not found.
            ValueError: If ``var_type`` is not a supported type.
            ValueError: If adding the property fails (e.g., name conflict).

        Example:
            Add a length variable::

                result = await varset_add_variable(
                    varset_name="Parameters",
                    var_name="Length",
                    var_type="Length",
                    value=100.0,
                    description="Total part length in mm",
                )
                # Returns {"var_name": "Length", "value": 100.0, ...}
        """
        bridge = await get_bridge()

        # Map friendly type names to FreeCAD property types
        type_map = {
            "Float": "App::PropertyFloat",
            "Integer": "App::PropertyInteger",
            "Bool": "App::PropertyBool",
            "String": "App::PropertyString",
            "Length": "App::PropertyLength",
            "Angle": "App::PropertyAngle",
        }

        code = f"""
doc = FreeCAD.ActiveDocument if {doc_name!r} is None else FreeCAD.getDocument({doc_name!r})
if doc is None:
    raise ValueError("No document found")

vs = doc.getObject({varset_name!r})
if vs is None:
    raise ValueError(f"VarSet not found: {varset_name!r}")

type_map = {type_map!r}
var_type_key = {var_type!r}
if var_type_key not in type_map:
    raise ValueError(
        f"Unsupported var_type {{var_type_key!r}}. "
        f"Choose from: {{', '.join(type_map)}}"
    )
prop_type = type_map[var_type_key]
var_name = {var_name!r}
group = {group!r}
description = {description!r}
initial_value = {value!r}

# Wrap in transaction for undo support
doc.openTransaction("Add VarSet Variable")
try:
    # Add the property if it doesn't already exist
    if var_name not in vs.PropertiesList:
        vs.addProperty(prop_type, var_name, group, description)

    # Set initial value if provided
    if initial_value is not None:
        # Convert bool strings for Bool type
        if prop_type == "App::PropertyBool":
            if isinstance(initial_value, str):
                initial_value = initial_value.lower() in ("true", "1", "yes")
            else:
                initial_value = bool(initial_value)
        setattr(vs, var_name, initial_value)

    doc.recompute()
    doc.commitTransaction()

    current_value = getattr(vs, var_name, None)
    _result_ = {{
        "varset_name": vs.Name,
        "var_name": var_name,
        "var_type": prop_type,
        "value": current_value,
        "group": group,
    }}
except Exception as _txn_err:
    doc.abortTransaction()
    raise _txn_err
"""
        result = await bridge.execute_python(code)
        if result.success and result.result:
            return result.result
        raise ValueError(result.error_traceback or "Failed to add variable")

    @mcp.tool()
    async def varset_get_variable(
        varset_name: str,
        var_name: str,
        doc_name: str | None = None,
    ) -> dict[str, Any]:
        """Get the value of a variable from a VarSet.

        Args:
            varset_name: Name of the VarSet object.
            var_name: Variable name to retrieve.
            doc_name: Document containing the VarSet. Uses active if None.

        Returns:
            Dictionary with variable information:
                - varset_name: VarSet object name
                - var_name: Variable name
                - value: Current variable value
                - var_type: Property type (e.g., "App::PropertyFloat")
                - group: Property group label

        Raises:
            ValueError: If no document is found.
            ValueError: If the VarSet object is not found.
            ValueError: If the variable does not exist in the VarSet.

        Example:
            Get a variable value::

                result = await varset_get_variable("Parameters", "Length")
                print(f"Length = {result['value']}")
        """
        bridge = await get_bridge()

        code = f"""
doc = FreeCAD.ActiveDocument if {doc_name!r} is None else FreeCAD.getDocument({doc_name!r})
if doc is None:
    raise ValueError("No document found")

vs = doc.getObject({varset_name!r})
if vs is None:
    raise ValueError(f"VarSet not found: {varset_name!r}")

var_name = {var_name!r}
if var_name not in vs.PropertiesList:
    raise ValueError(f"Variable not found in VarSet: {{var_name!r}}")

value = getattr(vs, var_name)
prop_type = vs.getTypeIdOfProperty(var_name)
group = vs.getGroupOfProperty(var_name)

_result_ = {{
    "varset_name": vs.Name,
    "var_name": var_name,
    "value": value,
    "var_type": prop_type,
    "group": group,
}}
"""
        result = await bridge.execute_python(code)
        if result.success and result.result:
            return result.result
        raise ValueError(result.error_traceback or "Failed to get variable")

    @mcp.tool()
    async def varset_set_variable(
        varset_name: str,
        var_name: str,
        value: str | int | float | bool,
        doc_name: str | None = None,
    ) -> dict[str, Any]:
        """Set the value of an existing variable in a VarSet.

        All objects in the document whose properties reference this variable
        via expressions are automatically recomputed.

        Args:
            varset_name: Name of the VarSet object.
            var_name: Variable name to update.
            value: New value for the variable. Must be compatible with the
                variable's type.
            doc_name: Document containing the VarSet. Uses active if None.

        Returns:
            Dictionary with updated variable information:
                - varset_name: VarSet object name
                - var_name: Variable name
                - value: New value after update

        Raises:
            ValueError: If no document is found.
            ValueError: If the VarSet object is not found.
            ValueError: If the variable does not exist in the VarSet.
            ValueError: If setting the value fails (type mismatch, etc.).

        Example:
            Update a parameter value::

                result = await varset_set_variable("Parameters", "Length", 150.0)
                # All objects referencing Parameters.Length are recomputed
        """
        bridge = await get_bridge()

        code = f"""
doc = FreeCAD.ActiveDocument if {doc_name!r} is None else FreeCAD.getDocument({doc_name!r})
if doc is None:
    raise ValueError("No document found")

vs = doc.getObject({varset_name!r})
if vs is None:
    raise ValueError(f"VarSet not found: {varset_name!r}")

var_name = {var_name!r}
if var_name not in vs.PropertiesList:
    raise ValueError(f"Variable not found in VarSet: {{var_name!r}}")

new_value = {value!r}

# Wrap in transaction for undo support
doc.openTransaction("Set VarSet Variable")
try:
    prop_type = vs.getTypeIdOfProperty(var_name)

    # Convert bool for Bool properties
    if prop_type == "App::PropertyBool":
        if isinstance(new_value, str):
            new_value = new_value.lower() in ("true", "1", "yes")
        else:
            new_value = bool(new_value)

    setattr(vs, var_name, new_value)
    doc.recompute()
    doc.commitTransaction()

    _result_ = {{
        "varset_name": vs.Name,
        "var_name": var_name,
        "value": getattr(vs, var_name),
    }}
except Exception as _txn_err:
    doc.abortTransaction()
    raise _txn_err
"""
        result = await bridge.execute_python(code)
        if result.success and result.result:
            return result.result
        raise ValueError(result.error_traceback or "Failed to set variable")

    @mcp.tool()
    async def varset_list_variables(
        varset_name: str,
        doc_name: str | None = None,
    ) -> dict[str, Any]:
        """List all variables in a VarSet with their current values.

        Args:
            varset_name: Name of the VarSet object.
            doc_name: Document containing the VarSet. Uses active if None.

        Returns:
            Dictionary with:
                - varset_name: VarSet object name
                - variables: List of variable dictionaries, each containing:
                    - name: Variable name
                    - value: Current value
                    - var_type: Property type (e.g., "App::PropertyFloat")
                    - group: Property group label
                    - description: Property description/tooltip

        Raises:
            ValueError: If no document is found.
            ValueError: If the VarSet object is not found.

        Example:
            List all parameters::

                result = await varset_list_variables("Parameters")
                for var in result["variables"]:
                    print(f"{var['name']} = {var['value']}")
        """
        bridge = await get_bridge()

        code = f"""
doc = FreeCAD.ActiveDocument if {doc_name!r} is None else FreeCAD.getDocument({doc_name!r})
if doc is None:
    raise ValueError("No document found")

vs = doc.getObject({varset_name!r})
if vs is None:
    raise ValueError(f"VarSet not found: {varset_name!r}")

# Built-in properties to exclude (not user-defined variables)
_builtin_props = {{
    "ExpressionEngine", "Label", "Label2", "Visibility",
}}

variables = []
for prop_name in vs.PropertiesList:
    if prop_name in _builtin_props:
        continue
    try:
        value = getattr(vs, prop_name)
        prop_type = vs.getTypeIdOfProperty(prop_name)
        group = vs.getGroupOfProperty(prop_name)
        desc = vs.getDocumentationOfProperty(prop_name)
        variables.append({{
            "name": prop_name,
            "value": value,
            "var_type": prop_type,
            "group": group,
            "description": desc,
        }})
    except Exception:
        pass

_result_ = {{
    "varset_name": vs.Name,
    "variables": variables,
}}
"""
        result = await bridge.execute_python(code)
        if result.success and result.result:
            return result.result
        raise ValueError(result.error_traceback or "Failed to list variables")

    @mcp.tool()
    async def varset_delete_variable(
        varset_name: str,
        var_name: str,
        doc_name: str | None = None,
    ) -> dict[str, Any]:
        """Delete a variable from a VarSet.

        Removes the property from the VarSet. Any expressions elsewhere in
        the document that reference this variable will become invalid after
        deletion; ensure they are updated or removed first.

        Args:
            varset_name: Name of the VarSet object.
            var_name: Variable name to delete.
            doc_name: Document containing the VarSet. Uses active if None.

        Returns:
            Dictionary with result:
                - success: Whether deletion succeeded
                - varset_name: VarSet object name
                - var_name: Deleted variable name

        Raises:
            ValueError: If no document is found.
            ValueError: If the VarSet object is not found.
            ValueError: If the variable does not exist in the VarSet.
            ValueError: If deleting the variable fails.

        Example:
            Remove an unused variable::

                result = await varset_delete_variable("Parameters", "OldLength")
                assert result["success"] is True
        """
        bridge = await get_bridge()

        code = f"""
doc = FreeCAD.ActiveDocument if {doc_name!r} is None else FreeCAD.getDocument({doc_name!r})
if doc is None:
    raise ValueError("No document found")

vs = doc.getObject({varset_name!r})
if vs is None:
    raise ValueError(f"VarSet not found: {varset_name!r}")

var_name = {var_name!r}
if var_name not in vs.PropertiesList:
    raise ValueError(f"Variable not found in VarSet: {{var_name!r}}")

# Wrap in transaction for undo support
doc.openTransaction("Delete VarSet Variable")
try:
    vs.removeProperty(var_name)
    doc.recompute()
    doc.commitTransaction()

    _result_ = {{
        "success": True,
        "varset_name": vs.Name,
        "var_name": var_name,
    }}
except Exception as _txn_err:
    doc.abortTransaction()
    raise _txn_err
"""
        result = await bridge.execute_python(code)
        if result.success and result.result:
            return result.result
        raise ValueError(result.error_traceback or "Failed to delete variable")
