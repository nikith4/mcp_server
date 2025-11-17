"""
Zoop RC Advance MCP Server (FastMCP)
=====================================
Vehicle registration verification service for Indian vehicles using Zoop API.

Installation:
    pip install fastmcp httpx python-dotenv

Test with MCP Inspector:
    1. npm install -g @modelcontextprotocol/cli
    2. mcp dev mcp_server/zoop_rc_server.py

Direct test:
    python mcp_server/zoop_rc_server.py
"""

import os
import sys
from typing import Optional, Dict, Any
from datetime import datetime
import httpx
from dotenv import load_dotenv
from fastmcp import FastMCP
from starlette.requests import Request
from starlette.responses import JSONResponse

# Load environment variables from parent directory
parent_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(parent_dir, ".env.local"))

# Initialize FastMCP server
mcp = FastMCP("Zoop RC Verification")


# Add health check endpoint at root
@mcp.custom_route("/", methods=["GET"])
async def health_check(request: Request) -> JSONResponse:
    """Health check endpoint to verify server is running"""
    return JSONResponse({
        "status": "healthy",
        "service": "Zoop RC Verification MCP Server",
        "version": "1.0.0",
        "mcp_endpoint": "/mcp",
        "message": "Server is running! Connect your MCP client to http://localhost:8001/mcp"
    })


@mcp.custom_route("/health", methods=["GET"])
async def health_status(request: Request) -> JSONResponse:
    """Detailed health status"""
    return JSONResponse({
        "status": "healthy",
        "environment": ZOOP_ENV,
        "api_configured": bool(ZOOP_APP_ID and ZOOP_API_KEY),
        "api_url": get_api_url()
    })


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


def get_api_url() -> str:
    """Get the appropriate API URL based on environment"""
    return ZOOP_ENDPOINTS.get(ZOOP_ENV, ZOOP_ENDPOINTS["test"])


def get_headers() -> Dict[str, str]:
    """Get authentication headers for Zoop API"""
    if not ZOOP_APP_ID or not ZOOP_API_KEY:
        raise ValueError("ZOOP_APP_ID and ZOOP_API_KEY must be set in .env.local")
    
    return {
        "app-id": ZOOP_APP_ID,
        "api-key": ZOOP_API_KEY,
        "Content-Type": "application/json"
    }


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
    
    Example:
        >>> result = await verify_vehicle_registration("OD14D5767")
        >>> print(result["owner"]["name"])
        "HURSHIKESHA PRADHAN"
        >>> print(result["vehicle"]["make_model"])
        "GLAMOUR CAST DRS"
    """
    
    # Clean vehicle number
    vehicle_number = vehicle_number.strip().upper().replace(" ", "").replace("-", "")
    
    # Generate task_id if not provided
    if not task_id:
        task_id = f"rc_verify_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    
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
    
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                get_api_url(),
                headers=get_headers(),
                json=payload
            )
            
            response.raise_for_status()
            data = response.json()
            
            # Check if verification was successful
            if data.get("success"):
                result = data.get("result", {})
                insurance = result.get("insurance", {})
                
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
                    "timestamp": data.get("response_timestamp")
                }
            else:
                response_code = data.get("response_code", "99")
                return {
                    "success": False,
                    "vehicle_number": vehicle_number,
                    "response_code": response_code,
                    "response_message": data.get("response_message"),
                    "error": RESPONSE_CODES.get(response_code, "Unknown error"),
                    "request_id": data.get("request_id")
                }
                
    except httpx.HTTPStatusError as e:
        return {
            "success": False,
            "vehicle_number": vehicle_number,
            "error": f"HTTP {e.response.status_code}: {e.response.text}",
            "error_type": "http_error"
        }
    except httpx.TimeoutException:
        return {
            "success": False,
            "vehicle_number": vehicle_number,
            "error": "Request timed out after 30 seconds",
            "error_type": "timeout"
        }
    except ValueError as e:
        return {
            "success": False,
            "vehicle_number": vehicle_number,
            "error": str(e),
            "error_type": "configuration_error"
        }
    except Exception as e:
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
    return await _verify_vehicle_registration_impl(vehicle_number, task_id)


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
    result = await _verify_vehicle_registration_impl(vehicle_number)
    
    if not result.get("success"):
        return result
    
    return {
        "success": True,
        "vehicle_number": vehicle_number,
        "owner_name": result.get("owner", {}).get("name"),
        "vehicle_make_model": result.get("vehicle", {}).get("make_model"),
        "insurance": result.get("insurance", {}),
        "request_id": result.get("request_id")
    }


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
    result = await _verify_vehicle_registration_impl(vehicle_number)
    
    if not result.get("success"):
        return result
    
    return {
        "success": True,
        "vehicle_number": vehicle_number,
        "owner": result.get("owner", {}),
        "vehicle_make_model": result.get("vehicle", {}).get("make_model"),
        "registration_location": result.get("registration", {}).get("location"),
        "request_id": result.get("request_id")
    }


@mcp.resource("config://zoop")
def get_zoop_config() -> str:
    """
    Get current Zoop API configuration and status.
    
    Returns configuration details and connection status.
    """
    return f"""
Zoop RC Verification API Configuration
======================================

Environment: {ZOOP_ENV}
API URL: {get_api_url()}
App ID: {'✅ Configured' if ZOOP_APP_ID else '❌ Not Set'}
API Key: {'✅ Configured' if ZOOP_API_KEY else '❌ Not Set'}

Status: {'✅ Ready' if (ZOOP_APP_ID and ZOOP_API_KEY) else '❌ Not Configured'}

To configure:
1. Create/edit .env.local file in project root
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
    codes_doc = "Zoop RC Advance API Response Codes\n" + "="*50 + "\n\n"
    
    for code, description in RESPONSE_CODES.items():
        codes_doc += f"{code}: {description}\n"
    
    return codes_doc


# Simple test function
async def test_server():
    """Test the server with sample data"""
    print("\n" + "="*70)
    print("🧪 TESTING ZOOP RC MCP SERVER (FastMCP)")
    print("="*70)
    
    # Check configuration
    print("\n📋 Configuration:")
    print(f"   Environment: {ZOOP_ENV}")
    print(f"   API URL: {get_api_url()}")
    print(f"   App ID: {'✅ Configured' if ZOOP_APP_ID else '❌ Missing'}")
    print(f"   API Key: {'✅ Configured' if ZOOP_API_KEY else '❌ Missing'}")
    
    if not ZOOP_APP_ID or not ZOOP_API_KEY:
        print("\n❌ Error: Missing credentials!")
        print("\nPlease set in .env.local:")
        print("   ZOOP_APP_ID=your-app-id")
        print("   ZOOP_API_KEY=your-api-key")
        print("\nNote: The .env.local file should be in the project root directory:")
        print(f"   {parent_dir}/.env.local")
        return
    
    # Test with sample vehicle number
    print("\n🔍 Testing vehicle verification...")
    test_vehicle = "OD14D5767"  # Sample from docs
    
    print(f"   Vehicle: {test_vehicle}")
    print("   Calling Zoop API...\n")
    
    result = await _verify_vehicle_registration_impl(test_vehicle)
    
    if result.get("success"):
        print("✅ SUCCESS! Vehicle verified:")
        print(f"   Owner: {result.get('owner', {}).get('name')}")
        print(f"   Vehicle: {result.get('vehicle', {}).get('make_model')}")
        print(f"   Location: {result.get('registration', {}).get('location')}")
        print(f"   Status: {result.get('registration', {}).get('status')}")
        
        insurance = result.get('insurance', {})
        if insurance.get('company'):
            print(f"   Insurance: {insurance.get('company')}")
            print(f"   Expires: {insurance.get('expiry_date')}")
        else:
            print("   Insurance: No data")
    else:
        print("❌ FAILED:")
        print(f"   Error: {result.get('error')}")
        print(f"   Code: {result.get('response_code')}")
    
    print("\n" + "="*70)
    print("✅ Test complete!")
    print("\nNext steps:")
    print("   1. Test with MCP Inspector:")
    print("      mcp dev mcp_server/zoop_rc_server.py")
    print("\n   2. Or run as server:")
    print("      python mcp_server/zoop_rc_server.py")
    print("="*70 + "\n")


if __name__ == "__main__":
    import asyncio
    
    # If running directly, run test
    if False:
        asyncio.run(test_server())
    else:
        # Otherwise run as MCP server
        mcp.run(transport="http", host="0.0.0.0", port=8001)
