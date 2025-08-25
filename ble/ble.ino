#include <ArduinoBLE.h>
#include <CapacitiveSensor.h>

// Capacitive sensor setup
CapacitiveSensor capSensor = CapacitiveSensor(4, 2);
long threshold = 200000;
unsigned long lastTouchTime = 0;
unsigned long debounceDelay = 500;  // Increased
bool touching = false;
unsigned long touchStartTime = 0;

// Debug and calibration variables
long minValue = 99999;
long maxValue = -99999;
long baselineValue = 0;
const int calibrationSamples = 50;
int sampleCount = 0;
bool calibrated = false;

// // Movement detection
// long lastValue = 0;
// long movementThreshold = 200;
// bool isMoving = false;

// BLE Service and Characteristics
BLEService touchService("12345678-1234-1234-1234-123456789abc");
BLEIntCharacteristic rawValueChar("12345678-1234-1234-1234-123456789ab1", BLERead | BLENotify);
BLEIntCharacteristic touchStateChar("12345678-1234-1234-1234-123456789ab2", BLERead | BLENotify);
BLEStringCharacteristic touchEventChar("12345678-1234-1234-1234-123456789ab3", BLERead | BLENotify, 50);

void setup() {
    Serial.begin(9600);
    
    // Initialize BLE
    if (!BLE.begin()) {
        Serial.println("Starting BLE failed!");
        while (1);
    }

    BLE.setLocalName("WheelchairTouch");
    BLE.setAdvertisedService(touchService);

    touchService.addCharacteristic(rawValueChar);
    touchService.addCharacteristic(touchStateChar);
    touchService.addCharacteristic(touchEventChar);

    BLE.addService(touchService);

    rawValueChar.writeValue(0);
    touchStateChar.writeValue(0);
    touchEventChar.writeValue("Calibrating...");

    BLE.advertise();
    
    Serial.println("=== WHEELCHAIR TOUCH SENSOR DEBUG ===");
    Serial.println("Starting calibration...");
    Serial.println("DON'T TOUCH the sensor during calibration!");
    
    // Calibration phase
    calibrateBaseline();
}

void calibrateBaseline() {
    long total = 0;
    int validSamples = 0;
    
    for (int i = 0; i < calibrationSamples; i++) {
        long value = capSensor.capacitiveSensor(200);
        
        if (value != -2 and value != 0) {  // Valid reading
            total += value;
            validSamples++;
            
            if (value < minValue) minValue = value;
            if (value > maxValue) maxValue = value;
            
            Serial.print("Calibration sample ");
            Serial.print(i + 1);
            Serial.print("/");
            Serial.print(calibrationSamples);
            Serial.print(": ");
            Serial.println(value);
        }
        
        delay(100);
    }
    
    if (validSamples > 0) {
        baselineValue = total / validSamples;
        
        calibrated = true;
        
        Serial.println("\n=== CALIBRATION COMPLETE ===");
        Serial.print("Baseline value: ");
        Serial.println(baselineValue);
        Serial.print("Min value: ");
        Serial.println(minValue);
        Serial.print("Max value: ");
        Serial.println(maxValue);
        Serial.println("Touch the sensor to test...\n");
        
        touchEventChar.writeValue("Calibrated");
    } else {
        Serial.println("Calibration failed.");
    }
}

void loop() {
    BLEDevice central = BLE.central();
    
    if (central) {
        Serial.print("BLE Connected to: ");
        Serial.println(central.address());
        
        while (central.connected()) {
            if (calibrated) {
                handleTouchSensor();
            }
            delay(50);
        }
        
        Serial.println("BLE Disconnected");
    }
    
    if (calibrated) {
        handleTouchSensor();
    }
    delay(100);
}

void handleTouchSensor() {
    long touchValue = capSensor.capacitiveSensor(200);
    unsigned long now = millis();

    // Skip timeout readings
    if (touchValue == -2) {
        Serial.println("Sensor timeout.");
        return;
    }

    // // Detect movement
    // long changeAmount = abs(touchValue - lastValue);
    // if (changeAmount > movementThreshold) {
    //     isMoving = true;
    // } else {
    //     isMoving = false;
    // }
    
    // Calculate difference from baseline
    long difference = abs(baselineValue - touchValue);  // How much different
    
    // Always update BLE characteristic
    rawValueChar.writeValue(touchValue);
    
    // Detailed debug output
    Serial.print("Raw: ");
    Serial.print(touchValue);
    Serial.print(" | Baseline: ");
    Serial.print(baselineValue);
    Serial.print(" | Diff: ");
    Serial.print(difference);
    Serial.print(" | Touching: ");
    Serial.print(touching ? "YES" : "NO");
    Serial.println("");
    
    // Only process touch when not moving (or use stricter thresholds)
    // if (!isMoving || difference > 150) {
    if (difference > threshold) {  // Stricter threshold when moving
        
        // Touch detection (looking for values BELOW baseline)
        if (difference > threshold && (now - lastTouchTime > debounceDelay)) {
            if(!touching) {
                Serial.println(" | >>> TOUCH DETECTED <<<");
                touching = true;
                touchStartTime = now;
                touchStateChar.writeValue(1);
                
                String touchStart = "TOUCH_START:" + String(now) + ":" + String(touchValue);
                touchEventChar.writeValue(touchStart.c_str());
            }
        }
    } else if (touching && difference <= threshold) {  // Release threshold
        Serial.println(" | >>> TOUCH RELEASED <<<");
        unsigned long touchDuration = now - touchStartTime;
        touching = false;
        lastTouchTime = now;
        touchStateChar.writeValue(0);
        
        String touchEnd = "TOUCH_END:" + String(touchStartTime) + ":" + String(now) + ":" + String(touchDuration);
        touchEventChar.writeValue(touchEnd.c_str());
    }
    
    // lastValue = touchValue;
}