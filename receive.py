import asyncio
import struct
from bleak import BleakClient, BleakScanner
from datetime import datetime, timedelta
import matplotlib.pyplot as plt

TOUCH_SERVICE_UUID = "12345678-1234-1234-1234-123456789abc"
RAW_VALUE_CHAR_UUID = "12345678-1234-1234-1234-123456789ab1"
TOUCH_STATE_CHAR_UUID = "12345678-1234-1234-1234-123456789ab2"
TOUCH_EVENT_CHAR_UUID = "12345678-1234-1234-1234-123456789ab3"

class TouchSensorReader:
    def __init__(self):
        self.client = None
        self.device_address = None
        self.connected = False
        self.raw_values = []  # Store (timestamp, value)
        self.live_plot_enabled = True
        self.fig = None
        self.ax = None
        self.line = None
        self.window_seconds = 5  # Only keep last 5 seconds
        
    async def find_device(self, device_name="Arduino", timeout=10):
        """Scan for the touch sensor device"""
        print(f"Scanning for BLE device '{device_name}'...")
        
        devices = await BleakScanner.discover(timeout=timeout)

        print(f"Found {len(devices)} BLE devices:")
        for device in devices:
            print(f"  - {device.name or 'Unknown'} ({device.address})")
            if device.name == device_name:
                print(f"Found target device: {device.name} ({device.address})")
                self.device_address = device.address
                return True
                
        print(f"Device '{device_name}' not found")
        print("Available devices:")
        for device in devices:
            if device.name:
                print(f"  - {device.name}")
        return False
    
    async def connect(self):
        """Connect to the touch sensor"""
        if not self.device_address:
            print("No device address available. Run find_device() first.")
            return False
            
        try:
            self.client = BleakClient(self.device_address)
            await self.client.connect()
            self.connected = True
            print(f"Connected to {self.device_address}")
            
            # Verify the service exists (compatible with newer bleak versions)
            try:
                services = await self.client.get_services()
                service_found = False
                for service in services:
                    if service.uuid.lower() == TOUCH_SERVICE_UUID.lower():
                        service_found = True
                        print(f"Touch service found: {service.uuid}")
                        break
                
                if not service_found:
                    print("Warning: Touch service not found!")
            except AttributeError:
                # Newer bleak versions don't have get_services()
                print("Service verification skipped (bleak version compatibility)")
                
            return True
            
        except Exception as e:
            print(f"Failed to connect: {e}")
            return False
    
    async def disconnect(self):
        """Disconnect from the device"""
        if self.client and self.connected:
            await self.client.disconnect()
            self.connected = False
            print("Disconnected")
    
    def setup_live_plot(self):
        plt.ion()
        self.fig, self.ax = plt.subplots()
        self.line, = self.ax.plot([], [], label='Raw Value')
        self.ax.set_xlabel('Time (s)')
        self.ax.set_ylabel('Raw Value')
        self.ax.set_title('Touch Sensor Raw Values (Live)')
        self.ax.legend()
        # Set fixed y-axis range for capacitive sensor (typically 0-1000+)
        self.ax.set_ylim(0, 80000)
        self.fig.show()
        self.fig.canvas.draw()

    def update_live_plot(self):
        if not self.live_plot_enabled or not self.raw_values:
            return
        # Only keep last 5 seconds of data
        now = datetime.now()
        self.raw_values = [(t, v) for t, v in self.raw_values if (now - t).total_seconds() <= self.window_seconds]
        if not self.raw_values:
            return
        times, values = zip(*self.raw_values)
        t0 = times[0]
        times_sec = [(t - t0).total_seconds() for t in times]
        self.line.set_data(times_sec, values)
        # Only autoscale x-axis, keep y-axis fixed
        self.ax.relim()
        # self.ax.autoscale_view()
        self.ax.autoscale_view(scaley=False)
        self.fig.canvas.draw()
        self.fig.canvas.flush_events()

    def raw_value_callback(self, sender, data):
        """Handle raw capacitive sensor value notifications"""
        try:
            # Raw value is sent as a 4-byte integer (little endian)
            raw_value = struct.unpack('<i', data)[0]
            timestamp = datetime.now().strftime('%H:%M:%S.%f')[:-3]
            print(f"[{timestamp}] Raw Value: {raw_value}")
            # Store for plotting
            self.raw_values.append((datetime.now(), raw_value))
            self.update_live_plot()
        except Exception as e:
            print(f"Error parsing raw value: {e}")
    
    def touch_state_callback(self, sender, data):
        """Handle touch state notifications"""
        try:
            # Touch state is sent as a 4-byte integer (little endian)
            state = struct.unpack('<i', data)[0]
            timestamp = datetime.now().strftime('%H:%M:%S.%f')[:-3]
            state_text = "TOUCHING" if state == 1 else "NOT TOUCHING"
            print(f"[{timestamp}] Touch State: {state_text} ({state})")
        except Exception as e:
            print(f"Error parsing touch state: {e}")
    
    def touch_event_callback(self, sender, data):
        """Handle touch event notifications"""
        try:
            # Touch event is sent as a string
            event_string = data.decode('utf-8')
            timestamp = datetime.now().strftime('%H:%M:%S.%f')[:-3]
            print(f"[{timestamp}] Touch Event: {event_string}")
            
            # Parse event details
            if event_string.startswith("TOUCH_START:"):
                parts = event_string.split(':')
                if len(parts) >= 3:
                    start_time = parts[1]
                    raw_value = parts[2]
                    print(f"    → Touch started at {start_time}ms, raw value: {raw_value}")
                    
            elif event_string.startswith("TOUCH_END:"):
                parts = event_string.split(':')
                if len(parts) >= 5:
                    start_time = parts[1]
                    end_time = parts[2]
                    duration = parts[3]
                    raw_value = parts[4]
                    print(f"    → Touch ended. Duration: {duration}ms, final raw value: {raw_value}")
                    
        except Exception as e:
            print(f"Error parsing touch event: {e}")
    
    async def start_notifications(self):
        """Start receiving notifications from all characteristics"""
        if not self.connected:
            print("Not connected to device")
            return False
            
        try:
            print("Starting notifications...")
            
            await self.client.start_notify(RAW_VALUE_CHAR_UUID, self.raw_value_callback)
            print("Subscribed to raw value notifications")
            
            await self.client.start_notify(TOUCH_STATE_CHAR_UUID, self.touch_state_callback)
            print("✓ Subscribed to touch state notifications")
            
            # await self.client.start_notify(TOUCH_EVENT_CHAR_UUID, self.touch_event_callback)
            # print("Subscribed to touch event notifications")
            
            return True
            
        except Exception as e:
            print(f"Failed to start notifications: {e}")
            return False
    
    async def stop_notifications(self):
        """Stop receiving notifications"""
        if not self.connected:
            return
            
        try:
            await self.client.stop_notify(RAW_VALUE_CHAR_UUID)
            await self.client.stop_notify(TOUCH_STATE_CHAR_UUID)
            await self.client.stop_notify(TOUCH_EVENT_CHAR_UUID)
            print("Stopped all notifications")
        except Exception as e:
            print(f"Error stopping notifications: {e}")

    def plot_raw_values(self):
        if not self.raw_values:
            print("No raw values to plot.")
            return
        times, values = zip(*self.raw_values)
        # Convert times to seconds since start
        t0 = times[0]
        times_sec = [(t - t0).total_seconds() for t in times]
        plt.figure()
        plt.plot(times_sec, values, label='Raw Value')
        plt.xlabel('Time (s)')
        plt.ylabel('Raw Value')
        plt.title('Touch Sensor Raw Values Over Time')
        plt.legend()
        plt.show()

async def main():
    """Main function to run the touch sensor reader"""
    sensor_reader = TouchSensorReader()
    
    try:
        # Find the device
        if not await sensor_reader.find_device():
            print("Exiting: Device not found")
            return
        
        # Connect to the device
        if not await sensor_reader.connect():
            print("Exiting: Failed to connect")
            return
        
        # Start receiving notifications
        if not await sensor_reader.start_notifications():
            print("Exiting: Failed to start notifications")
            await sensor_reader.disconnect()
            return
        
        print("\n" + "="*50)
        print("Touch sensor is ready! Touch the sensor to see data.")
        print("Press Ctrl+C to stop...")
        print("="*50 + "\n")
        
        if sensor_reader.live_plot_enabled:
            sensor_reader.setup_live_plot()
        # Keep the program running to receive notifications
        try:
            while True:
                await asyncio.sleep(1)
        except KeyboardInterrupt:
            print("\nShutting down...")
            
    except Exception as e:
        print(f"Unexpected error: {e}")
    finally:
        # Clean up
        await sensor_reader.stop_notifications()
        await sensor_reader.disconnect()
        if not sensor_reader.live_plot_enabled:
            sensor_reader.plot_raw_values()

if __name__ == "__main__":
    # Install required package if not already installed
    try:
        import bleak
    except ImportError:
        print("Error: 'bleak' package not found.")
        print("Install it with: pip install bleak")
        exit(1)
    
    # Run the main function
    asyncio.run(main())