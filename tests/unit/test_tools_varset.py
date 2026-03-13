"""Unit tests for the VarSet tools module.

This module tests the VarSet tools for parametric design (FreeCAD 1.0+),
including variable creation, retrieval, modification, listing, and deletion.
All tests use mocked FreeCAD bridges to avoid requiring a running FreeCAD
instance.
"""

from collections.abc import Awaitable, Callable
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

from freecad_mcp.bridge.base import ExecutionResult

# Type aliases for fixtures
RegisteredTools = dict[str, Callable[..., Awaitable[Any]]]


class TestVarSetTools:
    """Tests for VarSet tools."""

    @pytest.fixture
    def mock_mcp(self) -> MagicMock:
        """Create a mock MCP server that captures tool registrations.

        Creates a MagicMock that simulates the FastMCP server's tool
        registration mechanism, storing registered tools in _registered_tools.

        Returns:
            MagicMock configured with a tool() decorator that captures
            registered tool functions.

        Raises:
            None.

        Example:
            mcp = mock_mcp()
            mcp._registered_tools["tool_name"]  # Access registered tool
        """
        mcp = MagicMock()
        registered_tools: dict[str, Callable[..., Awaitable[Any]]] = {}
        mcp._registered_tools = registered_tools

        def tool_decorator() -> Callable[
            [Callable[..., Awaitable[Any]]], Callable[..., Awaitable[Any]]
        ]:
            def wrapper(
                func: Callable[..., Awaitable[Any]],
            ) -> Callable[..., Awaitable[Any]]:
                registered_tools[func.__name__] = func
                return func

            return wrapper

        mcp.tool = tool_decorator
        return mcp

    @pytest.fixture
    def mock_bridge(self) -> AsyncMock:
        """Create a mock FreeCAD bridge.

        Creates an AsyncMock that simulates the FreeCAD bridge's
        execute_python method for testing without a real FreeCAD instance.

        Returns:
            AsyncMock that can be configured with return values for
            execute_python calls.

        Raises:
            None.

        Example:
            mock_bridge.execute_python = AsyncMock(
                return_value=ExecutionResult(success=True, result={...})
            )
        """
        return AsyncMock()

    @pytest.fixture
    def register_tools(
        self, mock_mcp: MagicMock, mock_bridge: AsyncMock
    ) -> dict[str, Callable[..., Awaitable[Any]]]:
        """Register VarSet tools and return the registered functions.

        Imports and calls register_varset_tools with the mock MCP and
        bridge, returning the dictionary of registered tool functions.

        Args:
            mock_mcp: The mock MCP server fixture.
            mock_bridge: The mock bridge fixture.

        Returns:
            Dictionary mapping tool names to their async callable functions.

        Raises:
            None.

        Example:
            create = register_tools["varset_create"]
            result = await create(name="Params")
        """
        from freecad_mcp.tools.varset import register_varset_tools

        async def get_bridge() -> AsyncMock:
            return mock_bridge

        register_varset_tools(mock_mcp, get_bridge)
        return mock_mcp._registered_tools

    # =========================================================================
    # varset_create tests
    # =========================================================================

    @pytest.mark.asyncio
    async def test_varset_create_success(
        self, register_tools: RegisteredTools, mock_bridge: AsyncMock
    ) -> None:
        """Test varset_create creates a VarSet object with default name.

        Verifies that the varset_create tool successfully creates a new
        Std::VarSet object in the active document with the default name.

        Args:
            register_tools: Dictionary of registered VarSet tool functions.
            mock_bridge: Mock FreeCAD bridge for simulating execute_python calls.

        Returns:
            None.

        Raises:
            None.

        Example:
            result = await varset_create()
            assert result["type_id"] == "Std::VarSet"
        """
        mock_bridge.execute_python = AsyncMock(
            return_value=ExecutionResult(
                success=True,
                result={
                    "name": "VarSet",
                    "label": "VarSet",
                    "type_id": "Std::VarSet",
                },
                stdout="",
                stderr="",
                execution_time_ms=10.0,
            )
        )

        varset_create = register_tools["varset_create"]
        result = await varset_create()

        assert result["name"] == "VarSet"
        assert result["type_id"] == "Std::VarSet"
        mock_bridge.execute_python.assert_called_once()

    @pytest.mark.asyncio
    async def test_varset_create_with_name(
        self, register_tools: RegisteredTools, mock_bridge: AsyncMock
    ) -> None:
        """Test varset_create uses provided custom name.

        Verifies that the varset_create tool accepts and uses a custom
        name parameter when creating the VarSet object.

        Args:
            register_tools: Dictionary of registered VarSet tool functions.
            mock_bridge: Mock FreeCAD bridge for simulating execute_python calls.

        Returns:
            None.

        Raises:
            None.

        Example:
            result = await varset_create(name="Parameters")
            assert result["name"] == "Parameters"
        """
        mock_bridge.execute_python = AsyncMock(
            return_value=ExecutionResult(
                success=True,
                result={
                    "name": "Parameters",
                    "label": "Parameters",
                    "type_id": "Std::VarSet",
                },
                stdout="",
                stderr="",
                execution_time_ms=10.0,
            )
        )

        varset_create = register_tools["varset_create"]
        result = await varset_create(name="Parameters")

        assert result["name"] == "Parameters"

    @pytest.mark.asyncio
    async def test_varset_create_failure(
        self, register_tools: RegisteredTools, mock_bridge: AsyncMock
    ) -> None:
        """Test varset_create raises ValueError on execution failure.

        Verifies that the varset_create tool properly raises a ValueError
        when the FreeCAD bridge execution fails.

        Args:
            register_tools: Dictionary of registered VarSet tool functions.
            mock_bridge: Mock FreeCAD bridge configured to return failure.

        Returns:
            None.

        Raises:
            ValueError: When VarSet creation fails in FreeCAD.

        Example:
            # When FreeCAD execution fails, ValueError should be raised
            with pytest.raises(ValueError):
                await varset_create()
        """
        mock_bridge.execute_python = AsyncMock(
            return_value=ExecutionResult(
                success=False,
                result=None,
                stdout="",
                stderr="",
                error_traceback="AttributeError: type object 'Std::VarSet' not found",
                execution_time_ms=5.0,
            )
        )

        varset_create = register_tools["varset_create"]
        with pytest.raises(ValueError, match="Std::VarSet"):
            await varset_create()

    # =========================================================================
    # varset_add_variable tests
    # =========================================================================

    @pytest.mark.asyncio
    async def test_varset_add_variable_float(
        self, register_tools: RegisteredTools, mock_bridge: AsyncMock
    ) -> None:
        """Test varset_add_variable adds a Float variable successfully.

        Verifies that a Float variable can be added to a VarSet with a
        default value and that the response contains the correct type.

        Args:
            register_tools: Dictionary of registered VarSet tool functions.
            mock_bridge: Mock FreeCAD bridge for simulating execute_python calls.

        Returns:
            None.

        Raises:
            None.

        Example:
            result = await varset_add_variable("Params", "Length", "Float", 100.0)
            assert result["var_type"] == "App::PropertyFloat"
        """
        mock_bridge.execute_python = AsyncMock(
            return_value=ExecutionResult(
                success=True,
                result={
                    "varset_name": "Params",
                    "var_name": "Length",
                    "var_type": "App::PropertyFloat",
                    "value": 100.0,
                    "group": "Variables",
                },
                stdout="",
                stderr="",
                execution_time_ms=10.0,
            )
        )

        varset_add_variable = register_tools["varset_add_variable"]
        result = await varset_add_variable(
            varset_name="Params",
            var_name="Length",
            var_type="Float",
            value=100.0,
        )

        assert result["var_name"] == "Length"
        assert result["var_type"] == "App::PropertyFloat"
        assert result["value"] == 100.0
        mock_bridge.execute_python.assert_called_once()

    @pytest.mark.asyncio
    async def test_varset_add_variable_integer(
        self, register_tools: RegisteredTools, mock_bridge: AsyncMock
    ) -> None:
        """Test varset_add_variable adds an Integer variable successfully.

        Args:
            register_tools: Dictionary of registered VarSet tool functions.
            mock_bridge: Mock FreeCAD bridge for simulating execute_python calls.

        Returns:
            None.

        Raises:
            None.

        Example:
            result = await varset_add_variable("Params", "Count", "Integer", 5)
            assert result["var_type"] == "App::PropertyInteger"
        """
        mock_bridge.execute_python = AsyncMock(
            return_value=ExecutionResult(
                success=True,
                result={
                    "varset_name": "Params",
                    "var_name": "Count",
                    "var_type": "App::PropertyInteger",
                    "value": 5,
                    "group": "Variables",
                },
                stdout="",
                stderr="",
                execution_time_ms=10.0,
            )
        )

        varset_add_variable = register_tools["varset_add_variable"]
        result = await varset_add_variable(
            varset_name="Params",
            var_name="Count",
            var_type="Integer",
            value=5,
        )

        assert result["var_name"] == "Count"
        assert result["var_type"] == "App::PropertyInteger"
        assert result["value"] == 5

    @pytest.mark.asyncio
    async def test_varset_add_variable_string(
        self, register_tools: RegisteredTools, mock_bridge: AsyncMock
    ) -> None:
        """Test varset_add_variable adds a String variable successfully.

        Args:
            register_tools: Dictionary of registered VarSet tool functions.
            mock_bridge: Mock FreeCAD bridge for simulating execute_python calls.

        Returns:
            None.

        Raises:
            None.

        Example:
            result = await varset_add_variable("Params", "Material", "String", "Steel")
            assert result["var_type"] == "App::PropertyString"
        """
        mock_bridge.execute_python = AsyncMock(
            return_value=ExecutionResult(
                success=True,
                result={
                    "varset_name": "Params",
                    "var_name": "Material",
                    "var_type": "App::PropertyString",
                    "value": "Steel",
                    "group": "Variables",
                },
                stdout="",
                stderr="",
                execution_time_ms=10.0,
            )
        )

        varset_add_variable = register_tools["varset_add_variable"]
        result = await varset_add_variable(
            varset_name="Params",
            var_name="Material",
            var_type="String",
            value="Steel",
        )

        assert result["var_name"] == "Material"
        assert result["var_type"] == "App::PropertyString"
        assert result["value"] == "Steel"

    @pytest.mark.asyncio
    async def test_varset_add_variable_length(
        self, register_tools: RegisteredTools, mock_bridge: AsyncMock
    ) -> None:
        """Test varset_add_variable adds a Length variable successfully.

        Args:
            register_tools: Dictionary of registered VarSet tool functions.
            mock_bridge: Mock FreeCAD bridge for simulating execute_python calls.

        Returns:
            None.

        Raises:
            None.

        Example:
            result = await varset_add_variable("Params", "Depth", "Length", 50.0)
            assert result["var_type"] == "App::PropertyLength"
        """
        mock_bridge.execute_python = AsyncMock(
            return_value=ExecutionResult(
                success=True,
                result={
                    "varset_name": "Params",
                    "var_name": "Depth",
                    "var_type": "App::PropertyLength",
                    "value": 50.0,
                    "group": "Variables",
                },
                stdout="",
                stderr="",
                execution_time_ms=10.0,
            )
        )

        varset_add_variable = register_tools["varset_add_variable"]
        result = await varset_add_variable(
            varset_name="Params",
            var_name="Depth",
            var_type="Length",
            value=50.0,
        )

        assert result["var_name"] == "Depth"
        assert result["var_type"] == "App::PropertyLength"

    @pytest.mark.asyncio
    async def test_varset_add_variable_failure(
        self, register_tools: RegisteredTools, mock_bridge: AsyncMock
    ) -> None:
        """Test varset_add_variable raises ValueError on execution failure.

        Verifies that the varset_add_variable tool raises a ValueError
        when the FreeCAD bridge execution fails.

        Args:
            register_tools: Dictionary of registered VarSet tool functions.
            mock_bridge: Mock FreeCAD bridge configured to return failure.

        Returns:
            None.

        Raises:
            ValueError: When adding a variable fails in FreeCAD.

        Example:
            with pytest.raises(ValueError, match="VarSet not found"):
                await varset_add_variable("NonExistent", "Length")
        """
        mock_bridge.execute_python = AsyncMock(
            return_value=ExecutionResult(
                success=False,
                result=None,
                stdout="",
                stderr="",
                error_traceback="ValueError: VarSet not found: 'NonExistent'",
                execution_time_ms=5.0,
            )
        )

        varset_add_variable = register_tools["varset_add_variable"]
        with pytest.raises(ValueError, match="VarSet not found"):
            await varset_add_variable(varset_name="NonExistent", var_name="Length")

    # =========================================================================
    # varset_get_variable tests
    # =========================================================================

    @pytest.mark.asyncio
    async def test_varset_get_variable_success(
        self, register_tools: RegisteredTools, mock_bridge: AsyncMock
    ) -> None:
        """Test varset_get_variable retrieves a variable value.

        Verifies that the varset_get_variable tool successfully retrieves
        the value and metadata of a variable from a VarSet.

        Args:
            register_tools: Dictionary of registered VarSet tool functions.
            mock_bridge: Mock FreeCAD bridge for simulating execute_python calls.

        Returns:
            None.

        Raises:
            None.

        Example:
            result = await varset_get_variable("Params", "Length")
            assert result["value"] == 100.0
        """
        mock_bridge.execute_python = AsyncMock(
            return_value=ExecutionResult(
                success=True,
                result={
                    "varset_name": "Params",
                    "var_name": "Length",
                    "value": 100.0,
                    "var_type": "App::PropertyFloat",
                    "group": "Variables",
                },
                stdout="",
                stderr="",
                execution_time_ms=10.0,
            )
        )

        varset_get_variable = register_tools["varset_get_variable"]
        result = await varset_get_variable(varset_name="Params", var_name="Length")

        assert result["var_name"] == "Length"
        assert result["value"] == 100.0
        assert result["var_type"] == "App::PropertyFloat"
        mock_bridge.execute_python.assert_called_once()

    @pytest.mark.asyncio
    async def test_varset_get_variable_not_found(
        self, register_tools: RegisteredTools, mock_bridge: AsyncMock
    ) -> None:
        """Test varset_get_variable raises ValueError when variable not found.

        Args:
            register_tools: Dictionary of registered VarSet tool functions.
            mock_bridge: Mock FreeCAD bridge configured to return failure.

        Returns:
            None.

        Raises:
            ValueError: When the variable does not exist in the VarSet.

        Example:
            with pytest.raises(ValueError, match="Variable not found"):
                await varset_get_variable("Params", "NonExistent")
        """
        mock_bridge.execute_python = AsyncMock(
            return_value=ExecutionResult(
                success=False,
                result=None,
                stdout="",
                stderr="",
                error_traceback="ValueError: Variable not found in VarSet: 'NonExistent'",
                execution_time_ms=5.0,
            )
        )

        varset_get_variable = register_tools["varset_get_variable"]
        with pytest.raises(ValueError, match="Variable not found"):
            await varset_get_variable(varset_name="Params", var_name="NonExistent")

    # =========================================================================
    # varset_set_variable tests
    # =========================================================================

    @pytest.mark.asyncio
    async def test_varset_set_variable_success(
        self, register_tools: RegisteredTools, mock_bridge: AsyncMock
    ) -> None:
        """Test varset_set_variable updates a variable value.

        Verifies that the varset_set_variable tool successfully updates the
        value of a variable and returns the new value.

        Args:
            register_tools: Dictionary of registered VarSet tool functions.
            mock_bridge: Mock FreeCAD bridge for simulating execute_python calls.

        Returns:
            None.

        Raises:
            None.

        Example:
            result = await varset_set_variable("Params", "Length", 200.0)
            assert result["value"] == 200.0
        """
        mock_bridge.execute_python = AsyncMock(
            return_value=ExecutionResult(
                success=True,
                result={
                    "varset_name": "Params",
                    "var_name": "Length",
                    "value": 200.0,
                },
                stdout="",
                stderr="",
                execution_time_ms=10.0,
            )
        )

        varset_set_variable = register_tools["varset_set_variable"]
        result = await varset_set_variable(
            varset_name="Params",
            var_name="Length",
            value=200.0,
        )

        assert result["var_name"] == "Length"
        assert result["value"] == 200.0
        mock_bridge.execute_python.assert_called_once()

    @pytest.mark.asyncio
    async def test_varset_set_variable_failure(
        self, register_tools: RegisteredTools, mock_bridge: AsyncMock
    ) -> None:
        """Test varset_set_variable raises ValueError on failure.

        Verifies that the varset_set_variable tool raises a ValueError
        when the FreeCAD bridge execution fails.

        Args:
            register_tools: Dictionary of registered VarSet tool functions.
            mock_bridge: Mock FreeCAD bridge configured to return failure.

        Returns:
            None.

        Raises:
            ValueError: When setting the variable value fails.

        Example:
            with pytest.raises(ValueError):
                await varset_set_variable("Params", "Missing", 999)
        """
        mock_bridge.execute_python = AsyncMock(
            return_value=ExecutionResult(
                success=False,
                result=None,
                stdout="",
                stderr="",
                error_traceback="ValueError: Variable not found in VarSet: 'Missing'",
                execution_time_ms=5.0,
            )
        )

        varset_set_variable = register_tools["varset_set_variable"]
        with pytest.raises(ValueError, match="Variable not found"):
            await varset_set_variable(
                varset_name="Params", var_name="Missing", value=999
            )

    # =========================================================================
    # varset_list_variables tests
    # =========================================================================

    @pytest.mark.asyncio
    async def test_varset_list_variables_success(
        self, register_tools: RegisteredTools, mock_bridge: AsyncMock
    ) -> None:
        """Test varset_list_variables returns all variables.

        Verifies that the varset_list_variables tool returns a list of all
        user-defined variables in the VarSet with their values and types.

        Args:
            register_tools: Dictionary of registered VarSet tool functions.
            mock_bridge: Mock FreeCAD bridge for simulating execute_python calls.

        Returns:
            None.

        Raises:
            None.

        Example:
            result = await varset_list_variables("Params")
            assert len(result["variables"]) == 2
        """
        mock_bridge.execute_python = AsyncMock(
            return_value=ExecutionResult(
                success=True,
                result={
                    "varset_name": "Params",
                    "variables": [
                        {
                            "name": "Length",
                            "value": 100.0,
                            "var_type": "App::PropertyFloat",
                            "group": "Variables",
                            "description": "Part length",
                        },
                        {
                            "name": "Count",
                            "value": 3,
                            "var_type": "App::PropertyInteger",
                            "group": "Variables",
                            "description": "",
                        },
                    ],
                },
                stdout="",
                stderr="",
                execution_time_ms=10.0,
            )
        )

        varset_list_variables = register_tools["varset_list_variables"]
        result = await varset_list_variables(varset_name="Params")

        assert result["varset_name"] == "Params"
        assert len(result["variables"]) == 2
        assert result["variables"][0]["name"] == "Length"
        assert result["variables"][1]["name"] == "Count"
        mock_bridge.execute_python.assert_called_once()

    @pytest.mark.asyncio
    async def test_varset_list_variables_empty(
        self, register_tools: RegisteredTools, mock_bridge: AsyncMock
    ) -> None:
        """Test varset_list_variables returns empty list for empty VarSet.

        Verifies that the varset_list_variables tool returns an empty list
        when the VarSet has no user-defined variables.

        Args:
            register_tools: Dictionary of registered VarSet tool functions.
            mock_bridge: Mock FreeCAD bridge for simulating execute_python calls.

        Returns:
            None.

        Raises:
            None.

        Example:
            result = await varset_list_variables("EmptyParams")
            assert result["variables"] == []
        """
        mock_bridge.execute_python = AsyncMock(
            return_value=ExecutionResult(
                success=True,
                result={
                    "varset_name": "EmptyParams",
                    "variables": [],
                },
                stdout="",
                stderr="",
                execution_time_ms=10.0,
            )
        )

        varset_list_variables = register_tools["varset_list_variables"]
        result = await varset_list_variables(varset_name="EmptyParams")

        assert result["varset_name"] == "EmptyParams"
        assert result["variables"] == []

    @pytest.mark.asyncio
    async def test_varset_list_variables_failure(
        self, register_tools: RegisteredTools, mock_bridge: AsyncMock
    ) -> None:
        """Test varset_list_variables raises ValueError when VarSet not found.

        Args:
            register_tools: Dictionary of registered VarSet tool functions.
            mock_bridge: Mock FreeCAD bridge configured to return failure.

        Returns:
            None.

        Raises:
            ValueError: When the VarSet does not exist.

        Example:
            with pytest.raises(ValueError, match="VarSet not found"):
                await varset_list_variables("NonExistent")
        """
        mock_bridge.execute_python = AsyncMock(
            return_value=ExecutionResult(
                success=False,
                result=None,
                stdout="",
                stderr="",
                error_traceback="ValueError: VarSet not found: 'NonExistent'",
                execution_time_ms=5.0,
            )
        )

        varset_list_variables = register_tools["varset_list_variables"]
        with pytest.raises(ValueError, match="VarSet not found"):
            await varset_list_variables(varset_name="NonExistent")

    # =========================================================================
    # varset_delete_variable tests
    # =========================================================================

    @pytest.mark.asyncio
    async def test_varset_delete_variable_success(
        self, register_tools: RegisteredTools, mock_bridge: AsyncMock
    ) -> None:
        """Test varset_delete_variable removes a variable successfully.

        Verifies that the varset_delete_variable tool successfully removes
        a variable from the VarSet and returns success status.

        Args:
            register_tools: Dictionary of registered VarSet tool functions.
            mock_bridge: Mock FreeCAD bridge for simulating execute_python calls.

        Returns:
            None.

        Raises:
            None.

        Example:
            result = await varset_delete_variable("Params", "OldLength")
            assert result["success"] is True
        """
        mock_bridge.execute_python = AsyncMock(
            return_value=ExecutionResult(
                success=True,
                result={
                    "success": True,
                    "varset_name": "Params",
                    "var_name": "OldLength",
                },
                stdout="",
                stderr="",
                execution_time_ms=10.0,
            )
        )

        varset_delete_variable = register_tools["varset_delete_variable"]
        result = await varset_delete_variable(
            varset_name="Params", var_name="OldLength"
        )

        assert result["success"] is True
        assert result["var_name"] == "OldLength"
        mock_bridge.execute_python.assert_called_once()

    @pytest.mark.asyncio
    async def test_varset_delete_variable_not_found(
        self, register_tools: RegisteredTools, mock_bridge: AsyncMock
    ) -> None:
        """Test varset_delete_variable raises ValueError when variable missing.

        Verifies that the varset_delete_variable tool raises a ValueError
        when the specified variable does not exist in the VarSet.

        Args:
            register_tools: Dictionary of registered VarSet tool functions.
            mock_bridge: Mock FreeCAD bridge configured to return failure.

        Returns:
            None.

        Raises:
            ValueError: When the variable does not exist in the VarSet.

        Example:
            with pytest.raises(ValueError, match="Variable not found"):
                await varset_delete_variable("Params", "NonExistent")
        """
        mock_bridge.execute_python = AsyncMock(
            return_value=ExecutionResult(
                success=False,
                result=None,
                stdout="",
                stderr="",
                error_traceback="ValueError: Variable not found in VarSet: 'NonExistent'",
                execution_time_ms=5.0,
            )
        )

        varset_delete_variable = register_tools["varset_delete_variable"]
        with pytest.raises(ValueError, match="Variable not found"):
            await varset_delete_variable(varset_name="Params", var_name="NonExistent")

    # =========================================================================
    # Registration tests
    # =========================================================================

    def test_all_tools_registered(self, register_tools: RegisteredTools) -> None:
        """Test that all expected VarSet tools are registered.

        Verifies that register_varset_tools registers all six expected tool
        functions with the MCP server.

        Args:
            register_tools: Dictionary of registered VarSet tool functions.

        Returns:
            None.

        Raises:
            None.

        Example:
            assert "varset_create" in register_tools
        """
        expected_tools = {
            "varset_create",
            "varset_add_variable",
            "varset_get_variable",
            "varset_set_variable",
            "varset_list_variables",
            "varset_delete_variable",
        }
        assert expected_tools.issubset(set(register_tools.keys()))
