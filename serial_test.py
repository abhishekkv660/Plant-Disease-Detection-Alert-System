import serial
import time
import sys

def test_serial_connection(port='COM8', baud_rate=9600, message=b'1'):
    """
    Test script to send data to a serial device.
    
    Args:
        port (str): COM port to connect to (default: COM8)
        baud_rate (int): Baud rate for the connection (default: 9600)
        message (bytes): Message to send (default: b'1')
    
    Returns:
        bool: True if successful, False otherwise
    """
    try:
        print(f"Attempting to connect to {port} at {baud_rate} baud...")
        
        # Open serial connection
        ser = serial.Serial(port, baud_rate, timeout=1)
        
        # Wait for connection to establish
        time.sleep(2)
        
        if ser.is_open:
            print(f"Connection established to {port}")
            
            # Send the message
            print(f"Sending message: {message}")
            ser.write(message)
            
            # Wait for data to be sent
            time.sleep(0.5)
            
            # Close the connection
            ser.close()
            print(f"Message sent and connection closed successfully")
            return True
            
    except serial.SerialException as e:
        print(f"Error: {str(e)}")
        return False

if __name__ == "__main__":
    # Default settings
    port = 'COM8'
    baud_rate = 9600
    message = b'0'  # Default to send '1' (device works)
    
    # Parse command line arguments if provided
    if len(sys.argv) > 1:
        message_arg = sys.argv[1]
        if message_arg in ['0', '1']:
            message = message_arg.encode()
            print(f"Using command line value: {message_arg}")
    
    # Display message meaning
    if message == b'1':
        print("Testing with value '1' (device works)")
    else:
        print("Testing with value '0' (device not works)")
    
    # Try different ports if the specified one fails
    if not test_serial_connection(port, baud_rate, message):
        alternative_ports = ['COM3', 'COM4', 'COM5', 'COM6', 'COM7', 'COM9']
        print(f"\nFailed to connect to {port}. Trying alternative ports...")
        
        for alt_port in alternative_ports:
            print(f"\nAttempting connection on {alt_port}...")
            if test_serial_connection(alt_port, baud_rate, message):
                print(f"\nSuccess! Use '{alt_port}' in your main application.")
                break
        else:
            print("\nCould not connect to any COM port. Please check your device connection and port settings.")