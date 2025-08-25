#include <CapacitiveSensor.h>

//TODO: Print out the raw value and let it update on the serial plot
// Raw value
// Non-hard coded threshold
// Put it on the wheelchair and test
//Try exposed wire instead of copper tape

//Durability of copper tape

CapacitiveSensor capSensor = CapacitiveSensor(4, 2);
long threshold = 1150;  // calibrate
unsigned long lastTouchTime = 0;
unsigned long debounceDelay = 300;  // milliseconds
bool touching = false;
unsigned long touchStartTime = 0;

void setup() {
    Serial.begin(9600);
}

void loop() {
    long touchValue = capSensor.capacitiveSensor(40);
    unsigned long now = millis();

    Serial.println(touchValue);

    if (touchValue > threshold && (now - lastTouchTime > debounceDelay)) {
        //touch detected but no printing yet
        // Serial.println("touch detected");
        if(!touching){
            touching = true;
            touchStartTime = now;
        }
        Serial.println("TOUCHING");
    } else if (touching && (touchValue != -2 && touchValue <= threshold)) {
        // Touch released - NOW print the info
        Serial.println("Touch released!");
        Serial.print("Touch value was: ");
        Serial.println(touchValue);
        Serial.print("Touch started at: ");
        Serial.println(touchStartTime);
        Serial.print("Touch ended at: ");
        Serial.println(now);
        Serial.print("Touch duration: ");
        Serial.print(now - touchStartTime);
        Serial.println(" ms");
        Serial.println("---");

        touching = false;
        lastTouchTime = now;  // Update debounce timer
    }

    delay(300);
}