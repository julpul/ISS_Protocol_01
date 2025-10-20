#include <Arduino.h>

#define TRIGER_PIN 11
#define ECHO_PIN 12
#define ANALOG_READ_IR_LEFT A4
#define DIGITAL_READ_IR_LEFT 7
#define ANALOG_READ_IR_RIGHT A5
#define DIGITAL_READ_IR_RIGHT 8

#define PIN_LEFT_MOTOR_SPEED 5
#define PIN_LEFT_MOTOR_FORWARD A0
#define PIN_LEFT_MOTOR_REVERSE A1
#define PIN_LEFT_ENCODER 2

#define PIN_RIGHT_MOTOR_SPEED 6
#define PIN_RIGHT_MOTOR_FORWARD A2
#define PIN_RIGHT_MOTOR_REVERSE A3
#define PIN_RIGHT_ENCODER 3

static const unsigned long BAUD = 115200;
static const size_t LINE_BUF = 128;
static const size_t CMD_BUF = 8;
static const size_t PAYLOAD_BUF = 64;
static const size_t CRC_BUF = 4;

uint8_t crc8_calc(const uint8_t* data, size_t len) {
  uint8_t crc = 0x00;
  for (size_t i = 0; i < len; ++i) {
    crc ^= data[i];
    for (uint8_t b = 0; b < 8; ++b) {
      if (crc & 0x80) crc = (crc << 1) ^ 0x07;
      else            crc = (crc << 1);
    }
  }
  return crc;
}
void trimWS(char* s) {
    if (s == NULL) return;
    char* end = s + strlen(s) - 1;
    while (end > s && isspace((unsigned char)*end)) {
        *end = '\0';
        end--;
    }
    char* start = s;
    while (*start && isspace((unsigned char)*start)) {
        start++;
    }
    if (s != start) memmove(s, start, strlen(start) + 1);
}

bool parseFrame(char* line, char* cmd, char* payload, char* crcHex) {
    trimWS(line);

    char* p1 = strchr(line, '|');
    if (p1 == NULL) return false;
    char* p2 = strchr(p1 + 1, '|');
    if (p2 == NULL) return false;

    *p1 = '\0';
    *p2 = '\0';

    char* cmd_ptr = line;
    char* payload_ptr = p1 + 1;
    char* crc_ptr = p2 + 1;

    trimWS(cmd_ptr);
    trimWS(payload_ptr);
    trimWS(crc_ptr);

    
    strncpy(cmd, cmd_ptr, CMD_BUF - 1);
    cmd[CMD_BUF - 1] = '\0';
    
    strncpy(payload, payload_ptr, PAYLOAD_BUF - 1);
    payload[PAYLOAD_BUF - 1] = '\0';
    
    strncpy(crcHex, crc_ptr, CRC_BUF - 1);
    crcHex[CRC_BUF - 1] = '\0';

    return true;
}
void sendOK(const char* msg)   { Serial.print("ACK "); Serial.println(msg); }
void sendERR(const char* msg)  { Serial.print("NACK "); Serial.println(msg); }

void handleCommand(const char* cmd, const char* payload) {
    static char buffer[PAYLOAD_BUF + 40]; 

    if (strcmp(cmd, "PING") == 0) {
        sendOK("DONG-BADABONG");
    } else if (strcmp(cmd, "M") == 0) {
        sprintf(buffer, "RUCH wykonany na dystans %s cm", payload);
        sendOK(buffer);
    } else if (strcmp(cmd, "R") == 0) {
        sprintf(buffer, "OBROT wykonany o %s deg", payload);
        sendOK(buffer);
    } else if (strcmp(cmd, "V") == 0) {
        sprintf(buffer, "PREDKOSC ustawiona na %s", payload);
        sendOK(buffer);
    } else if (strcmp(cmd, "S") == 0) {
        sendOK("ROBOT ZATRZYMANY");
    } else if (strcmp(cmd, "B") == 0) {
        sendOK("SONAR odczytano: 35 cm"); 
    } else if (strcmp(cmd, "I") == 0) {
        sendOK("IR: dczyt czujnika IR np. dziala");
    } else {
        sprintf(buffer, "nieznana komenda: %s", cmd);
        sendERR(buffer);
    }
}

void setup() {
    Serial.begin(BAUD);
    while (!Serial) { ; }
    Serial.println("OK firmware start"); 
}

void loop() {
    static char lineBuf[LINE_BUF];
    static char cmdBuf[CMD_BUF];
    static char payloadBuf[PAYLOAD_BUF];
    static char crcHexBuf[CRC_BUF];
    static char bodyBuf[LINE_BUF]; 

    if (Serial.available() > 0) {
        size_t len = Serial.readBytesUntil('\n', lineBuf, LINE_BUF - 1);
        if (len == 0) return;
        lineBuf[len] = '\0'; 


        if (!parseFrame(lineBuf, cmdBuf, payloadBuf, crcHexBuf)) {
            sendERR("FORMAT");
            return;
        }

        snprintf(bodyBuf, LINE_BUF, "%s|%s", cmdBuf, payloadBuf);

        if (strlen(crcHexBuf) != 2) {
            sendERR("CRC_LEN");
            return;
        }

        uint8_t crcExpected = 0;
        {
            int hi = isdigit(crcHexBuf[0]) ? (crcHexBuf[0] - '0') : (toupper(crcHexBuf[0]) - 'A' + 10);
            int lo = isdigit(crcHexBuf[1]) ? (crcHexBuf[1] - '0') : (toupper(crcHexBuf[1]) - 'A' + 10);
            if (hi < 0 || hi > 15 || lo < 0 || lo > 15) {
                sendERR("CRC_HEX");
                return;
            }
            crcExpected = (uint8_t)((hi << 4) | lo);
        }

        uint8_t crcComputed = crc8_calc((const uint8_t*)bodyBuf, strlen(bodyBuf));

        if (crcComputed != crcExpected) {
            char crcErrBuf[10];
            sprintf(crcErrBuf, "CRC %02X", crcComputed); // %02X to format HEX
            sendERR(crcErrBuf);
            return;
        }

        handleCommand(cmdBuf, payloadBuf);
    }
}