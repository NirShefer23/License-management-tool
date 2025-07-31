# Polarion License Management Automation Tool

A comprehensive Python tool for automating and simplifying the management of user licenses in Polarion. This tool provides an interactive interface for querying, adding, removing, and switching user licenses with robust validation and safety checks.

## Features

- **Database Integration**: Connect to Polarion PostgreSQL database to fetch active users
- **License Configuration Parsing**: Parse and manipulate Polarion license configuration text
- **User License Queries**: Check license status for specific users
- **Inactive User Detection**: Identify users with licenses who are no longer in the system
- **License Management**: Add, remove, and switch user licenses with validation
- **Change Tracking**: Comprehensive audit trail of all modifications
- **Safety Checks**: Multiple validation layers to prevent errors
- **Backup Creation**: Automatic backup of original configuration before changes

## Installation

1. **Clone or download the tool files**
2. **Install Python dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

## Prerequisites

- Python 3.7 or higher
- Access to Polarion PostgreSQL database (optional, for user data)
- Polarion license configuration text

## Usage

### Basic Usage

Run the tool:
```bash
python polarion_license_manager.py
```

### Interactive Menu Options

1. **Query user license status** - Check if specific users have licenses
2. **List inactive users with licenses** - Find users who left but still have licenses
3. **Add user(s) to license** - Grant licenses to new users
4. **Remove user(s) from license** - Revoke licenses from users
5. **Switch user license type** - Change a user's license category
6. **Show current license summary** - View all current license assignments
7. **Apply changes and generate output** - Save modifications to files
8. **Exit** - Close the program

### Program Flow

1. **User Data Source Selection**:
   - Choose between database connection or Excel file import
   - If database: provide connection parameters
   - If Excel: provide file path

2. **License Configuration Input**:
   - Provide license configuration from file or paste directly

3. **Main Operations**:
   - Use the interactive menu for license management operations

### Database Connection

When prompted, you can choose to connect to the Polarion database to fetch active user information. This provides:
- User ID, full name, and email validation
- Detection of inactive users
- Enhanced user identification by name/email

**Database Parameters**:
- Host (default: localhost)
- Port (default: 5432)
- Database name
- Username
- Password

### License Configuration Input

You can provide the license configuration in two ways:
1. **File**: Specify a text file containing the license configuration
2. **Paste**: Directly paste the configuration text into the terminal

### License Configuration Format

The tool expects Polarion license configuration text in the following format:

```
# ------------------------------- POLARION ALM --------------------------------
# NAMED USERS:
namedALMUser1=admin
namedALMUser2=alm
# namedALMUser3=john.doe        (commented out)

# CONCURRENT USERS:
# concurrentALMUser1=admin      (placeholder)

# -------------------------------- POLARION QA --------------------------------
# NAMED USERS:
# namedQAUser1=admin           (no active named QA users)

# CONCURRENT USERS:
concurrentQAUser1=s_Koblenz_CI
```

**Key Format Rules**:
- Lines starting with `#` are comments and ignored
- Active licenses follow pattern: `{type}{category}User{index}={user_id}`
- Index numbers ≥ 5000 are considered placeholders and ignored
- Empty assignments (e.g., `namedQAUser2=`) are ignored

## License Categories

The tool supports all standard Polarion license types:
- **ALM** - Application Lifecycle Management
- **QA** - Quality Assurance
- **Requirements** - Requirements Management
- **Pro** - Professional
- **Reviewer** - Review

Each category supports both **Named** and **Concurrent** license types.

## Safety Features

### Validation Checks
- User existence verification
- Duplicate license prevention
- License conflict detection
- Configuration format validation

### Confirmation Prompts
- All modifications require explicit confirmation
- Summary of changes before application
- Option to cancel at any step

### Backup and Recovery
- Automatic backup of original configuration
- Detailed change logs
- Error handling with rollback capability

## Output Files

The tool generates several output files:

1. **Backup File**: `polarion_license_backup_YYYYMMDD_HHMMSS.txt`
   - Original configuration before any changes

2. **Updated Configuration**: `polarion_license_updated_YYYYMMDD_HHMMSS.txt`
   - Modified license configuration ready for Polarion

3. **Change Summary**: `polarion_license_changes_YYYYMMDD_HHMMSS.txt`
   - Complete audit trail with before/after comparison

4. **Log File**: `polarion_license_manager.log`
   - Detailed operation log for troubleshooting

## Example Workflows

### Adding New Users
1. Run the tool and connect to database or import from Excel
2. Choose option 3 (Add user(s) to license)
3. Enter user identifiers (name/email/ID)
4. Select license type and assignment type
5. Confirm changes
6. Apply and save updated configuration

### Cleaning Up Inactive Users
1. Run the tool and connect to database or import from Excel
2. Choose option 2 (List inactive users)
3. Review the list of inactive users with licenses
4. Choose to remove them automatically
5. Apply changes and save updated configuration

### Checking License Status
1. Run the tool and connect to database or import from Excel
2. Choose option 1 (Query user license status)
3. Enter user identifiers (comma-separated)
4. Review the license status report

## Error Handling

The tool includes comprehensive error handling:
- Database connection failures
- Invalid license configuration format
- User not found scenarios
- File I/O errors
- Validation failures

All errors are logged with detailed information for troubleshooting.

## Security Considerations

- Database credentials are not logged
- Sensitive information is handled securely
- File permissions are respected
- Input validation prevents injection attacks

## Troubleshooting

### Common Issues

1. **Database Connection Failed**
   - Verify database credentials
   - Check network connectivity
   - Ensure PostgreSQL is running

2. **License Configuration Parse Error**
   - Verify the configuration format
   - Check for special characters
   - Ensure proper section headers

3. **User Not Found**
   - Verify user exists in Polarion
   - Check spelling of user identifiers
   - Ensure database connection is working

### Log Files

Check the log file (`polarion_license_manager.log`) for detailed error information and operation history.

## Support

For issues or questions:
1. Check the log file for error details
2. Verify all prerequisites are met
3. Review the configuration format
4. Ensure database connectivity

## Version History

- **v1.0**: Initial release with comprehensive license management features

## License

This tool is provided as-is for internal use. Please ensure compliance with your organization's security and usage policies. 