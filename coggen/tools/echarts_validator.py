"""
ECharts configuration validation module.

Provides validation for ECharts option configuration with multiple validation levels:
- Fast validation: only checks JSON serialization
- Full validation: uses real JavaScript execution for validation
"""

import json
import subprocess
import tempfile
import os


def validate_echarts_option(echarts_option):
    """
    Validate ECharts configuration using JavaScript.
    
    Args:
        echarts_option: ECharts configuration dictionary.
        
    Returns:
        dict: {
            "success": bool,
            "error_type": str,
            "error_message": str,
            "error_stage": str
        }
    """
    
    # Basic check: ensure it can be serialized to JSON
    try:
        if echarts_option is None:
            return {
                "success": False,
                "error_type": "NullError", 
                "error_message": "Option configuration is null",
                "error_stage": "basic_validation"
            }
            
        option_json = json.dumps(echarts_option, ensure_ascii=False)
    except Exception as e:
        return {
            "success": False,
            "error_type": "SerializationError",
            "error_message": f"Option cannot be serialized to JSON: {str(e)}",
            "error_stage": "json_serialization"
        }
    
    # Use JavaScript for validation
    return _validate_with_javascript(option_json)


def validate_echarts_option_fast(echarts_option):
    """
    Fast ECharts configuration validation (without network-dependent JavaScript validation).
    Only performs basic JSON serialization checks, suitable for batch validation.
    """
    try:
        if echarts_option is None:
            return {
                "success": False,
                "error_type": "NullError",
                "error_message": "Option configuration is null",
                "error_stage": "basic_validation"
            }
            
        # Only check if it can be serialized to JSON
        json.dumps(echarts_option, ensure_ascii=False)
        
        return {
            "success": True,
            "error_type": None,
            "error_message": "Option configuration passed basic validation (fast mode)",
            "error_stage": "completed"
        }
        
    except Exception as e:
        return {
            "success": False,
            "error_type": "ValidationError",
            "error_message": f"Fast validation failed: {str(e)}",
            "error_stage": "fast_validation"
        }


def _validate_with_javascript(option_json):
    """
    Validate ECharts configuration using Node.js and a local ECharts library (following the official example approach).
    """
    import subprocess
    import tempfile
    
    # Check if local ECharts file exists
    tools_dir = os.path.dirname(os.path.abspath(__file__))
    echarts_path = os.path.join(tools_dir, 'echarts.min.js')
    
    if not os.path.exists(echarts_path):
        # Try to download
        from tools.download_echarts import download_echarts
        if not download_echarts():
            return {
                "success": False,
                "error_type": "EnvironmentError",
                "error_message": "Cannot obtain ECharts library, please run: python tools/download_echarts.py",
                "error_stage": "environment_setup"
            }
    
    # Create validation script - following the official ECharts example approach
    js_script = f'''
const {{ JSDOM }} = require('jsdom');
const fs = require('fs');
const path = require('path');

// Read local ECharts file
const echartsPath = '{echarts_path.replace("\\", "/")}';
const echartsCode = fs.readFileSync(echartsPath, 'utf-8');

// Create HTML environment with ECharts
const dom = new JSDOM(`
<!DOCTYPE html>
<html>
<body>
    <div id="main" style="width: 600px; height: 400px;"></div>
</body>
</html>`, {{
    runScripts: "dangerously",
    pretendToBeVisual: true,
    beforeParse(window) {{
        // Canvas API mock
        window.HTMLCanvasElement.prototype.getContext = function() {{
            return {{
                fillRect: () => {{}},
                clearRect: () => {{}},
                getImageData: () => ({{ data: [] }}),
                putImageData: () => {{}},
                createImageData: () => ({{}}),
                setTransform: () => {{}},
                drawImage: () => {{}},
                save: () => {{}},
                restore: () => {{}},
                beginPath: () => {{}},
                moveTo: () => {{}},
                lineTo: () => {{}},
                closePath: () => {{}},
                stroke: () => {{}},
                translate: () => {{}},
                scale: () => {{}},
                rotate: () => {{}},
                arc: () => {{}},
                fill: () => {{}},
                fillText: () => {{}},
                measureText: () => ({{ width: 0 }}),
                transform: () => {{}},
                rect: () => {{}},
                clip: () => {{}}
            }};
        }};
    }}
}});

// Execute ECharts code in window
dom.window.eval(echartsCode);

// Get window and document
const window = dom.window;
const document = window.document;
const echarts = window.echarts;

// Check if ECharts loaded successfully
if (!echarts) {{
    console.log(JSON.stringify({{
        "success": false,
        "error_type": "LoadError",
        "error_message": "ECharts library failed to load",
        "error_stage": "echarts_load"
    }}));
    process.exit(0);
}}

try {{
    // Following the official example code exactly
    var chartDom = document.getElementById('main');
    var myChart = echarts.init(chartDom);
    var option;
    
    option = {option_json};
    
    // Key: setOption validates the config and may throw errors
    option && myChart.setOption(option);
    
    // Check if any series was actually rendered
    var renderedOption = myChart.getOption();
    var hasValidSeries = false;
    
    if (renderedOption && renderedOption.series && renderedOption.series.length > 0) {{
        // Check if each series has a valid type
        for (var i = 0; i < renderedOption.series.length; i++) {{
            if (renderedOption.series[i].type) {{
                hasValidSeries = true;
                break;
            }}
        }}
    }}
    
    if (!hasValidSeries) {{
        // ECharts won't error, but no chart is actually rendered
        console.log(JSON.stringify({{
            "success": false,
            "error_type": "InvalidSeriesError",
            "error_message": "Invalid ECharts config: no renderable series (possibly missing type field)",
            "error_stage": "series_validation"
        }}));
    }} else {{
        // Validation truly passed
        console.log(JSON.stringify({{
            "success": true,
            "error_type": null,
            "error_message": "ECharts config validation passed",
            "error_stage": "completed"
        }}));
    }}
    
}} catch (error) {{
    // Catch real ECharts errors
    console.log(JSON.stringify({{
        "success": false,
        "error_type": "EChartsError",
        "error_message": `ECharts error: ${{error.message}}`,
        "error_stage": "echarts_setOption"
    }}));
}}
'''
    
    # Try to execute with Node.js
    try:
        # Check if Node.js is available
        subprocess.run(['node', '--version'], capture_output=True, check=True)
        
        # Create temporary script file
        with tempfile.NamedTemporaryFile(mode='w', suffix='.js', delete=False, encoding='utf-8') as temp_file:
            temp_file.write(js_script)
            temp_script_path = temp_file.name
        
        try:
            # Get the directory of the current script (tools directory)
            tools_dir = os.path.dirname(os.path.abspath(__file__))
            
            # Set NODE_PATH env var so Node.js can find node_modules
            env = os.environ.copy()
            env['NODE_PATH'] = os.path.join(tools_dir, 'node_modules')
            
            # Execute Node.js script
            result = subprocess.run([
                'node', temp_script_path
            ], capture_output=True, text=True, timeout=15, env=env, cwd=tools_dir)
            
            if result.returncode == 0 and result.stdout:
                try:
                    return json.loads(result.stdout.strip())
                except json.JSONDecodeError:
                    return {
                        "success": False,
                        "error_type": "OutputParseError",
                        "error_message": f"Cannot parse validation result: {result.stdout}",
                        "error_stage": "result_parsing"
                    }
            else:
                return {
                    "success": False,
                    "error_type": "NodeJSError",
                    "error_message": f"Node.js execution failed: {result.stderr or 'Unknown error'}",
                    "error_stage": "nodejs_execution"
                }
                
        finally:
            # Clean up temporary file
            try:
                os.unlink(temp_script_path)
            except:
                pass
                
    except FileNotFoundError:
        return {
            "success": False,
            "error_type": "NodeJSNotFound",
            "error_message": "Node.js is not installed, cannot perform JavaScript validation",
            "error_stage": "environment_check"
        }
    except subprocess.CalledProcessError:
        return {
            "success": False,
            "error_type": "NodeJSError", 
            "error_message": "Node.js is not available",
            "error_stage": "environment_check"
        }
    except subprocess.TimeoutExpired:
        return {
            "success": False,
            "error_type": "TimeoutError",
            "error_message": "JavaScript validation timed out",
            "error_stage": "javascript_execution"
        }
    except Exception as e:
        return {
            "success": False,
            "error_type": "ValidationError",
            "error_message": f"Error occurred during validation: {str(e)}",
            "error_stage": "validation_process"
        }


def validate_option_with_level(echarts_option, validation_level="full"):
    """
    Validate ECharts option configuration at a specified level.
    
    Args:
        echarts_option: ECharts configuration dictionary.
        validation_level: Validation level.
            - "fast": basic JSON serialization validation only
            - "full": full JavaScript validation (default)
    
    Returns:
        dict: Validation result.
    """
    
    if validation_level == "fast":
        return validate_echarts_option_fast(echarts_option)
    else:  # full
        return validate_echarts_option(echarts_option)


def test_option_validation():
    """Test the option validation function."""
    
    # Test case 1: valid option
    valid_option = {
        "title": {"text": "Test Chart"},
        "xAxis": {"type": "category", "data": ["A", "B", "C"]},
        "yAxis": {"type": "value"},
        "series": [{"type": "bar", "data": [1, 2, 3]}]
    }
    
    # Test case 2: invalid option - missing type (JavaScript will catch this)
    invalid_option_1 = {
        "series": [{"data": [1, 2, 3]}]  # missing type field
    }
    
    # Test case 3: None
    none_option = None
    
    test_cases = [
        ("Valid config", valid_option),
        ("Missing type field", invalid_option_1), 
        ("None config", none_option)
    ]
    
    print("=== ECharts JavaScript Validation Test ===")
    for name, option in test_cases:
        print(f"\nTest: {name}")
        result = validate_echarts_option(option)
        print(f"Result: {'PASS' if result['success'] else 'FAIL'}")
        if not result['success']:
            print(f"Error type: {result['error_type']}")
            print(f"Error message: {result['error_message']}")
            print(f"Error stage: {result['error_stage']}")
    
    print(f"\nNote:")
    print(f"  - Full validation requires Node.js and jsdom: cd tools && npm install")
    print(f"  - If Node.js is not available, an environment error is returned")
    print(f"  - JavaScript validation catches real ECharts config errors")


def test_browser_render_validation():
    """Test browser render validation functionality."""
    
    print("\n=== Browser Render Validation Test ===")
    
    # Test a valid config
    valid_option = {
        "title": {"text": "Browser Render Test"},
        "xAxis": {"type": "category", "data": ["Mon", "Tue", "Wed"]},
        "yAxis": {"type": "value"},
        "series": [{"type": "bar", "data": [120, 200, 150]}]
    }
    
    print("Testing browser render with valid config...")
    result = validate_echarts_option(valid_option)
    print(f"Result: {'PASS' if result['success'] else 'FAIL'}")
    if not result['success']:
        print(f"Error type: {result['error_type']}")
        print(f"Error message: {result['error_message']}")
        print(f"Error stage: {result['error_stage']}")
    
    # Test a problematic config
    print("\nTesting browser render with problematic config...")
    invalid_option = {
        "series": [{"type": "bar", "data": "invalid_data_type"}]  # data should be an array
    }
    
    result = validate_echarts_option(invalid_option)
    print(f"Result: {'PASS' if result['success'] else 'FAIL'}")
    if not result['success']:
        print(f"Error type: {result['error_type']}")
        print(f"Error message: {result['error_message']}")
        print(f"Error stage: {result['error_stage']}")


if __name__ == "__main__":
    print("="*50)
    print("ECharts Option Validation Demo")
    print("="*50)
    
    # Run basic tests
    test_option_validation()
    
    # Demo different validation levels
    print("\n=== Validation Level Demo ===")
    
    sample_option = {
        "title": {"text": "Sales Data"},
        "xAxis": {"type": "category", "data": ["Jan", "Feb", "Mar"]},
        "yAxis": {"type": "value"},
        "series": [{"type": "bar", "data": [120, 200, 150]}]
    }
    
    levels = ["fast", "full"]
    for level in levels:
        print(f"\n--- {level.upper()} Level Validation ---")
        result = validate_option_with_level(sample_option, level)
        print(f"Result: {'PASS' if result['success'] else 'FAIL'}")
        print(f"Message: {result['error_message']}")
        if not result['success']:
            print(f"Error type: {result['error_type']}")
            print(f"Error stage: {result['error_stage']}")
    
    print("\n" + "="*50)
    print("Validation demo completed")
    print("="*50)
    
    print("""
Usage Guide:

1. Fast validation (recommended for batch processing):
   from echarts_validator import validate_echarts_option_fast
   result = validate_echarts_option_fast(option)

2. Full validation (includes JavaScript validation):
   from echarts_validator import validate_echarts_option
   result = validate_echarts_option(option)

3. Choose validation level:
   from echarts_validator import validate_option_with_level
   result = validate_option_with_level(option, "fast")  # fast
   result = validate_option_with_level(option, "full")  # full

4. Validation result structure:
   {
       "success": bool,           # Whether validation passed
       "error_type": str,         # Error type (if failed)
       "error_message": str,      # Detailed error message
       "error_stage": str         # Stage where the error occurred
   }

Notes:
- Full mode requires Node.js and jsdom: cd tools && npm install
- JavaScript validation creates temporary files but cleans them up automatically
- Recommended to use fast mode for batch validation, full mode only for critical configs
    """) 