"""
Zoop RC Advance MCP Server (FastMCP) - v2 with Logging
========================================================
Vehicle registration verification service for Indian vehicles using Zoop API.
Enhanced with comprehensive request/response logging.

Installation:
    pip install fastmcp httpx python-dotenv

Run:
    python server_v2.py
"""

import os
import sys
import json
import logging
from typing import Optional, Dict, Any
from datetime import datetime
from pathlib import Path
import httpx
from dotenv import load_dotenv
from fastmcp import FastMCP
from starlette.requests import Request
from starlette.responses import JSONResponse

# Configure logging
LOG_DIR = Path(__file__).parent / "logs"
LOG_DIR.mkdir(exist_ok=True)

# Create formatters
detailed_formatter = logging.Formatter(
    '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)

# File handler for all logs
file_handler = logging.FileHandler(LOG_DIR / f"server_{datetime.now().strftime('%Y%m%d')}.log")
file_handler.setLevel(logging.DEBUG)
file_handler.setFormatter(detailed_formatter)

# File handler for tool call logs (separate file for easy tracking)
tool_call_handler = logging.FileHandler(LOG_DIR / f"tool_calls_{datetime.now().strftime('%Y%m%d')}.log")
tool_call_handler.setLevel(logging.INFO)
tool_call_handler.setFormatter(detailed_formatter)

# Console handler
console_handler = logging.StreamHandler(sys.stdout)
console_handler.setLevel(logging.INFO)
console_handler.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))

# Setup loggers
logger = logging.getLogger('ZoopMCPServer')
logger.setLevel(logging.DEBUG)
logger.addHandler(file_handler)
logger.addHandler(console_handler)

# Tool call logger (separate for detailed tool tracking)
tool_logger = logging.getLogger('ToolCalls')
tool_logger.setLevel(logging.INFO)
tool_logger.addHandler(tool_call_handler)
tool_logger.addHandler(console_handler)

logger.info("="*80)
logger.info("Zoop RC MCP Server v2 Starting Up")
logger.info("="*80)

# Load environment variables
parent_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
env_file = os.path.join(parent_dir, ".env.local")
if os.path.exists(env_file):
    load_dotenv(env_file)
    logger.info(f"Loaded environment from: {env_file}")
else:
    # Try loading from current directory
    current_env = Path(__file__).parent / ".env"
    if current_env.exists():
        load_dotenv(current_env)
        logger.info(f"Loaded environment from: {current_env}")
    else:
        logger.warning("No .env file found")

# Initialize FastMCP server
mcp = FastMCP("Zoop RC Verification v2")
logger.info("FastMCP server initialized")

# Configuration
ZOOP_APP_ID = os.getenv("ZOOP_APP_ID")
ZOOP_API_KEY = os.getenv("ZOOP_API_KEY")
ZOOP_ENV = os.getenv("ZOOP_ENV", "test")

ZOOP_ENDPOINTS = {
    "test": "https://test.zoop.one/api/v1/in/vehicle/rc/advance",
    "live": "https://live.zoop.one/api/v1/in/vehicle/rc/advance"
}

# Response code mappings
RESPONSE_CODES = {
    "100": "Valid Authentication",
    "101": "No Record Found",
    "102": "Multiple Records Found",
    "103": "Partial Record Found",
    "104": "Missing or Invalid Consent",
    "105": "Number of inputs exceeded",
    "106": "Invalid ID Number or Combination",
    "107": "Duplicate Transaction",
    "112": "Not authorized - low wallet balance",
    "113": "Wallet balance reaching zero",
    "114": "Invalid OTP",
    "99": "Unknown Error",
    "108": "Source Error - Government database error",
    "109": "Source Timed Out",
    "110": "Source Down - Government database unavailable",
    "111": "Internal Error - Zoop system error"
}

logger.info(f"Configuration loaded - Environment: {ZOOP_ENV}, API configured: {bool(ZOOP_APP_ID and ZOOP_API_KEY)}")


# Add health check endpoint at root
@mcp.custom_route("/", methods=["GET"])
async def health_check(request: Request) -> JSONResponse:
    """Health check endpoint to verify server is running"""
    logger.info("Health check requested")
    return JSONResponse({
        "status": "healthy",
        "service": "Zoop RC Verification MCP Server v2",
        "version": "2.0.0",
        "mcp_endpoint": "/mcp",
        "message": "Server is running with logging! Connect your MCP client to http://localhost:8001/mcp",
        "logs_directory": str(LOG_DIR)
    })


@mcp.custom_route("/health", methods=["GET"])
async def health_status(request: Request) -> JSONResponse:
    """Detailed health status"""
    logger.info("Detailed health check requested")
    return JSONResponse({
        "status": "healthy",
        "environment": ZOOP_ENV,
        "api_configured": bool(ZOOP_APP_ID and ZOOP_API_KEY),
        "api_url": get_api_url(),
        "logs_directory": str(LOG_DIR)
    })


def get_api_url() -> str:
    """Get the appropriate API URL based on environment"""
    return ZOOP_ENDPOINTS.get(ZOOP_ENV, ZOOP_ENDPOINTS["test"])


def get_headers() -> Dict[str, str]:
    """Get authentication headers for Zoop API"""
    if not ZOOP_APP_ID or not ZOOP_API_KEY:
        raise ValueError("ZOOP_APP_ID and ZOOP_API_KEY must be set in .env file")
    
    return {
        "app-id": ZOOP_APP_ID,
        "api-key": ZOOP_API_KEY,
        "Content-Type": "application/json"
    }


def log_tool_call(tool_name: str, incoming_args: Dict[str, Any], outgoing_response: Dict[str, Any]):
    """
    Log tool call details in a structured format
    
    Args:
        tool_name: Name of the tool being called
        incoming_args: Arguments passed to the tool
        outgoing_response: Response returned by the tool
    """
    log_entry = {
        "timestamp": datetime.now().isoformat(),
        "tool": tool_name,
        "incoming_request": incoming_args,
        "outgoing_response": {
            "success": outgoing_response.get("success"),
            "vehicle_number": outgoing_response.get("vehicle_number"),
            "response_code": outgoing_response.get("response_code"),
            "has_error": "error" in outgoing_response,
        }
    }
    
    # Log summary to tool logger
    tool_logger.info("="*80)
    tool_logger.info(f"TOOL CALL: {tool_name}")
    tool_logger.info(f"INCOMING REQUEST: {json.dumps(incoming_args, indent=2)}")
    
    if outgoing_response.get("success"):
        tool_logger.info(f"OUTGOING RESPONSE: SUCCESS")
        tool_logger.info(f"  Vehicle: {outgoing_response.get('vehicle_number')}")
        tool_logger.info(f"  Response Code: {outgoing_response.get('response_code')}")
        
        # Log key details based on tool
        if "owner" in outgoing_response:
            owner = outgoing_response.get("owner", {})
            tool_logger.info(f"  Owner: {owner.get('name')}")
        
        if "insurance" in outgoing_response:
            insurance = outgoing_response.get("insurance", {})
            tool_logger.info(f"  Insurance: {insurance.get('company', 'N/A')}")
            tool_logger.info(f"  Insurance Status: {insurance.get('status', 'N/A')}")
    else:
        tool_logger.error(f"OUTGOING RESPONSE: FAILED")
        tool_logger.error(f"  Error: {outgoing_response.get('error')}")
        tool_logger.error(f"  Error Type: {outgoing_response.get('error_type')}")
    
    # Log full response as JSON for detailed analysis
    tool_logger.debug(f"FULL RESPONSE: {json.dumps(outgoing_response, indent=2)}")
    tool_logger.info("="*80)


async def _verify_vehicle_registration_impl(
    vehicle_number: str,
    task_id: Optional[str] = None
) -> Dict[str, Any]:
    """
    Verify vehicle registration details from RC number for Indian vehicles.
    
    Retrieves comprehensive information including:
    - Owner details (name, address)
    - Vehicle specifications (make, model, year, color, fuel type)
    - Insurance details (company, policy number, expiry date)
    - Registration status and dates
    - Permit and tax information
    - Finance details (if vehicle is financed)
    
    Args:
        vehicle_number: Vehicle registration number (e.g., "OD14D5767", "MH12AB1234", "DL01CA1234")
                       Spaces and dashes are automatically removed.
        task_id: Optional unique task ID for tracking this request. Auto-generated if not provided.
    
    Returns:
        Comprehensive vehicle details including owner, vehicle, registration, and insurance information.
    """
    
    logger.debug(f"Starting vehicle verification for: {vehicle_number}")
    
    # Clean vehicle number
    original_number = vehicle_number
    vehicle_number = vehicle_number.strip().upper().replace(" ", "").replace("-", "")
    
    if original_number != vehicle_number:
        logger.debug(f"Vehicle number cleaned: '{original_number}' -> '{vehicle_number}'")
    
    # Generate task_id if not provided
    if not task_id:
        task_id = f"rc_verify_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        logger.debug(f"Generated task_id: {task_id}")
    
    # Prepare request payload
    payload = {
        "mode": "sync",
        "data": {
            "vehicle_registration_number": vehicle_number,
            "consent": "Y",
            "consent_text": "RC Advance is Verified by user"
        },
        "task_id": task_id
    }
    
    logger.info(f"Calling Zoop API for vehicle: {vehicle_number}")
    logger.debug(f"API URL: {get_api_url()}")
    logger.debug(f"Request payload: {json.dumps(payload, indent=2)}")
    
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            api_start = datetime.now()
            response = await client.post(
                get_api_url(),
                headers=get_headers(),
                json=payload
            )
            api_duration = (datetime.now() - api_start).total_seconds()
            
            logger.info(f"Zoop API response received in {api_duration:.2f}s - Status: {response.status_code}")
            
            response.raise_for_status()
            data = response.json()
            
            logger.debug(f"API Response: {json.dumps(data, indent=2)}")
            
            # Check if verification was successful
            if data.get("success"):
                result = data.get("result", {})
                insurance = result.get("insurance", {})
                
                logger.info(f"✅ Vehicle verified successfully: {vehicle_number}")
                logger.info(f"  Owner: {result.get('user_name')}")
                logger.info(f"  Vehicle: {result.get('vehicle_make_model')}")
                
                # Format response for easy consumption
                return {
                    "success": True,
                    "vehicle_number": vehicle_number,
                    "response_code": data.get("response_code"),
                    "response_message": data.get("response_message"),
                    
                    # Owner Information
                    "owner": {
                        "name": result.get("user_name"),
                        "father_name": result.get("father_name"),
                        "present_address": result.get("user_present_address"),
                        "permanent_address": result.get("user_permanent_address")
                    },
                    
                    # Vehicle Information
                    "vehicle": {
                        "make_model": result.get("vehicle_make_model"),
                        "maker": result.get("vehicle_maker_description"),
                        "color": result.get("vehicle_color"),
                        "fuel_type": result.get("vehicle_fuel_description"),
                        "body_type": result.get("body_type_description"),
                        "manufactured_date": result.get("vehicle_manufactured_date"),
                        "seating_capacity": result.get("vehicle_seating_capacity"),
                        "category": result.get("vehicle_category"),
                        "class_description": result.get("vehicle_class_description")
                    },
                    
                    # Registration Details
                    "registration": {
                        "number": result.get("rc_registration_number"),
                        "date": result.get("rc_registration_date"),
                        "location": result.get("rc_registration_location"),
                        "status": result.get("rc_status"),
                        "status_date": result.get("rc_status_as_on"),
                        "expiry_date": result.get("rc_expiry_date"),
                        "state_code": result.get("rc_state_code")
                    },
                    
                    # Insurance Information
                    "insurance": {
                        "company": insurance.get("company"),
                        "policy_number": insurance.get("policy_number"),
                        "expiry_date": insurance.get("expiry_date"),
                        "is_active": bool(insurance.get("expiry_date")),
                        "status": "Active" if insurance.get("expiry_date") else "No Insurance Data"
                    },
                    
                    # Financial Information
                    "finance": {
                        "financer": result.get("financer"),
                        "is_financed": bool(result.get("financer") and result.get("financer") != "NA")
                    },
                    
                    # Additional Details
                    "tax_valid_upto": result.get("rc_tax_upto"),
                    "permit": {
                        "type": result.get("rc_permit_type"),
                        "number": result.get("rc_permit_number"),
                        "expiry_date": result.get("rc_permit_expiry_date")
                    },
                    
                    # Metadata
                    "request_id": data.get("request_id"),
                    "task_id": data.get("task_id"),
                    "timestamp": data.get("response_timestamp"),
                    "api_duration_seconds": api_duration
                }
            else:
                response_code = data.get("response_code", "99")
                error_msg = RESPONSE_CODES.get(response_code, "Unknown error")
                
                logger.warning(f"❌ Vehicle verification failed: {vehicle_number}")
                logger.warning(f"  Response Code: {response_code}")
                logger.warning(f"  Error: {error_msg}")
                
                return {
                    "success": False,
                    "vehicle_number": vehicle_number,
                    "response_code": response_code,
                    "response_message": data.get("response_message"),
                    "error": error_msg,
                    "request_id": data.get("request_id"),
                    "api_duration_seconds": api_duration
                }
                
    except httpx.HTTPStatusError as e:
        logger.error(f"HTTP Error for vehicle {vehicle_number}: {e.response.status_code}")
        logger.error(f"Response: {e.response.text}")
        return {
            "success": False,
            "vehicle_number": vehicle_number,
            "error": f"HTTP {e.response.status_code}: {e.response.text}",
            "error_type": "http_error"
        }
    except httpx.TimeoutException:
        logger.error(f"Timeout error for vehicle {vehicle_number}")
        return {
            "success": False,
            "vehicle_number": vehicle_number,
            "error": "Request timed out after 30 seconds",
            "error_type": "timeout"
        }
    except ValueError as e:
        logger.error(f"Configuration error: {str(e)}")
        return {
            "success": False,
            "vehicle_number": vehicle_number,
            "error": str(e),
            "error_type": "configuration_error"
        }
    except Exception as e:
        logger.error(f"Unexpected error for vehicle {vehicle_number}: {str(e)}", exc_info=True)
        return {
            "success": False,
            "vehicle_number": vehicle_number,
            "error": str(e),
            "error_type": "unknown"
        }


@mcp.tool()
async def verify_vehicle_registration(
    vehicle_number: str,
    task_id: Optional[str] = None
) -> Dict[str, Any]:
    """
    Verify vehicle registration details from RC number for Indian vehicles.
    
    Retrieves comprehensive information including owner details, vehicle specifications,
    insurance details, registration status, and more.
    
    Args:
        vehicle_number: Vehicle registration number (e.g., "OD14D5767")
        task_id: Optional unique task ID for tracking
    
    Returns:
        Comprehensive vehicle details
    """
    # Log incoming request
    incoming_args = {
        "vehicle_number": vehicle_number,
        "task_id": task_id
    }
    
    tool_logger.info(f"🔧 Tool called: verify_vehicle_registration")
    logger.info(f"verify_vehicle_registration called with: {incoming_args}")
    
    # Execute the tool
    result = await _verify_vehicle_registration_impl(vehicle_number, task_id)
    
    # Log outgoing response
    log_tool_call("verify_vehicle_registration", incoming_args, result)
    
    return result


@mcp.tool()
async def check_insurance_status(vehicle_number: str) -> Dict[str, Any]:
    """
    Quick check for vehicle insurance status only.
    
    Returns only insurance-related information without full vehicle details.
    Useful for quickly verifying if a vehicle has active insurance during
    accident claim conversations.
    
    Args:
        vehicle_number: Vehicle registration number to check insurance for
    
    Returns:
        Insurance status with company name, policy number, and expiry date
    
    Example:
        >>> result = await check_insurance_status("OD14D5767")
        >>> print(result["insurance"]["company"])
        "Bajaj Allianz General Insurance Co. Ltd."
    """
    # Log incoming request
    incoming_args = {"vehicle_number": vehicle_number}
    
    tool_logger.info(f"🔧 Tool called: check_insurance_status")
    logger.info(f"check_insurance_status called with: {incoming_args}")
    
    result = await _verify_vehicle_registration_impl(vehicle_number)
    
    if not result.get("success"):
        log_tool_call("check_insurance_status", incoming_args, result)
        return result
    
    # Extract insurance-specific response
    insurance_result = {
        "success": True,
        "vehicle_number": vehicle_number,
        "owner_name": result.get("owner", {}).get("name"),
        "vehicle_make_model": result.get("vehicle", {}).get("make_model"),
        "insurance": result.get("insurance", {}),
        "request_id": result.get("request_id")
    }
    
    log_tool_call("check_insurance_status", incoming_args, insurance_result)
    
    return insurance_result


@mcp.tool()
async def get_vehicle_owner(vehicle_number: str) -> Dict[str, Any]:
    """
    Get only vehicle owner information.
    
    Convenience tool to extract just owner details for quick verification.
    
    Args:
        vehicle_number: Vehicle registration number
    
    Returns:
        Owner name and address details
    """
    # Log incoming request
    incoming_args = {"vehicle_number": vehicle_number}
    
    tool_logger.info(f"🔧 Tool called: get_vehicle_owner")
    logger.info(f"get_vehicle_owner called with: {incoming_args}")
    
    result = await _verify_vehicle_registration_impl(vehicle_number)
    
    if not result.get("success"):
        log_tool_call("get_vehicle_owner", incoming_args, result)
        return result
    
    # Extract owner-specific response
    owner_result = {
        "success": True,
        "vehicle_number": vehicle_number,
        "owner": result.get("owner", {}),
        "vehicle_make_model": result.get("vehicle", {}).get("make_model"),
        "registration_location": result.get("registration", {}).get("location"),
        "request_id": result.get("request_id")
    }
    
    log_tool_call("get_vehicle_owner", incoming_args, owner_result)
    
    return owner_result


@mcp.resource("config://zoop")
def get_zoop_config() -> str:
    """
    Get current Zoop API configuration and status.
    
    Returns configuration details and connection status.
    """
    logger.info("Resource accessed: config://zoop")
    return f"""
Zoop RC Verification API Configuration (v2)
============================================

Environment: {ZOOP_ENV}
API URL: {get_api_url()}
App ID: {'✅ Configured' if ZOOP_APP_ID else '❌ Not Set'}
API Key: {'✅ Configured' if ZOOP_API_KEY else '❌ Not Set'}

Status: {'✅ Ready' if (ZOOP_APP_ID and ZOOP_API_KEY) else '❌ Not Configured'}

Logging: ✅ Enabled
Logs Directory: {LOG_DIR}

To configure:
1. Create/edit .env file in project directory
2. Add: ZOOP_APP_ID=your-app-id
3. Add: ZOOP_API_KEY=your-api-key
4. Add: ZOOP_ENV=test (or 'live' for production)
"""


@mcp.resource("docs://response-codes")
def get_response_codes_doc() -> str:
    """
    Get documentation for all Zoop API response codes.
    
    Explains what each response code means.
    """
    logger.info("Resource accessed: docs://response-codes")
    codes_doc = "Zoop RC Advance API Response Codes\n" + "="*50 + "\n\n"
    
    for code, description in RESPONSE_CODES.items():
        codes_doc += f"{code}: {description}\n"
    
    return codes_doc


@mcp.resource("logs://recent")
def get_recent_logs() -> str:
    """
    Get recent tool call logs.
    
    Returns the last 50 lines of tool call logs.
    """
    logger.info("Resource accessed: logs://recent")
    
    tool_log_file = LOG_DIR / f"tool_calls_{datetime.now().strftime('%Y%m%d')}.log"
    
    if not tool_log_file.exists():
        return "No logs available for today."
    
    try:
        with open(tool_log_file, 'r') as f:
            lines = f.readlines()
            recent_lines = lines[-100:]  # Last 100 lines
            return f"Recent Tool Call Logs (last {len(recent_lines)} lines):\n\n" + "".join(recent_lines)
    except Exception as e:
        logger.error(f"Error reading logs: {str(e)}")
        return f"Error reading logs: {str(e)}"


if __name__ == "__main__":
    logger.info("="*80)
    logger.info("Starting FastMCP server with HTTP transport")
    logger.info(f"Logs will be written to: {LOG_DIR}")
    logger.info("="*80)
    
    try:
        # Run as MCP server
        mcp.run(transport="http", host="0.0.0.0", port=8001)
    except Exception as e:
        logger.error(f"Server failed to start: {str(e)}", exc_info=True)
        raise
