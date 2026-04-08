// ===== SENSORES =====
#define S0 25
#define S1 21
#define S2 26

// ===== MOTORES =====
#define ENB 5
#define IN1_L 22
#define IN2_L 23
#define ENA 4
#define IN1_R 18
#define IN2_R 19

// ===== PWM =====
#define CH_L 0
#define CH_R 1

// ===== PID =====
float Kp = 25.0;
float Kd = 25.0;

int VEL = 110;
int errorAnterior = 0;
int ultimoLado    = 0;
int contadorPerdida = 0;

struct Sensores { int izq, cen, der; };
Sensores datos;

#include "BluetoothSerial.h"
BluetoothSerial SerialBT;

unsigned long tAnterior = 0;

void setup() {
  Serial.begin(115200);
  pinMode(S0, INPUT); pinMode(S1, INPUT); pinMode(S2, INPUT);
  pinMode(IN1_L, OUTPUT); pinMode(IN2_L, OUTPUT);
  pinMode(IN1_R, OUTPUT); pinMode(IN2_R, OUTPUT);
  ledcSetup(CH_L, 1000, 8); ledcAttachPin(ENB, CH_L);
  ledcSetup(CH_R, 1000, 8); ledcAttachPin(ENA, CH_R);
  SerialBT.begin("ESP32-Robot");
  Serial.println("Bluetooth iniciado...");
}

void loop() {
  datos.izq = digitalRead(S0);
  datos.cen = digitalRead(S1);
  datos.der = digitalRead(S2);

  unsigned long ahora = millis();
  unsigned long dt = ahora - tAnterior;
  tAnterior = ahora;

  // ===== SIN LÍNEA =====
  if (datos.izq==0 && datos.cen==0 && datos.der==0) {
    contadorPerdida++;
    if (contadorPerdida < 1000) {
      if      (ultimoLado == -1) motores(0, VEL);
      else if (ultimoLado ==  1) motores(VEL, 0);
      else                       motores(VEL, VEL);
    } else {
      motores(0, 0);
    }
    // Enviar aunque no haya línea
    if (SerialBT.connected()) {
      String p = "{\"izq\":0,\"cen\":0,\"der\":0,\"err\":0,\"dt\":" + String(dt) + "}\n";
      SerialBT.print(p);
    }
    delay(10); return;
  }

  contadorPerdida = 0;

  // ===== ERROR CON PESOS =====
  int error = 0;
  if      (datos.izq==1 && datos.cen==0 && datos.der==0) { error = -2; ultimoLado = -1; }
  else if (datos.izq==1 && datos.cen==1 && datos.der==0) { error = -1; ultimoLado = -1; }
  else if (datos.izq==0 && datos.cen==1 && datos.der==0) { error =  0; ultimoLado =  0; }
  else if (datos.izq==0 && datos.cen==1 && datos.der==1) { error =  1; ultimoLado =  1; }
  else if (datos.izq==0 && datos.cen==0 && datos.der==1) { error =  2; ultimoLado =  1; }
  else if (datos.izq==1 && datos.cen==1 && datos.der==1) { error =  0; ultimoLado =  0; }

  // ===== PD =====
  float correccion = (Kp * error) + (Kd * (error - errorAnterior));
  errorAnterior = error;

  int velIzq = constrain(VEL + correccion, 0, 255);
  int velDer = constrain(VEL - correccion, 0, 255);
  motores(velIzq, velDer);

  // ===== ENVÍO CON ERROR Y DT =====
  if (SerialBT.connected()) {
    String payload = "{\"izq\":" + String(datos.izq) +
                     ",\"cen\":" + String(datos.cen) +
                     ",\"der\":" + String(datos.der) +
                     ",\"err\":" + String(error) +
                     ",\"dt\":"  + String(dt) + "}\n";
    SerialBT.print(payload);
  }

  delay(10);
}

void motores(int velIzq, int velDer) {
  ledcWrite(CH_L, abs(velIzq));
  ledcWrite(CH_R, abs(velDer));
  digitalWrite(IN1_L, velIzq >= 0 ? HIGH : LOW);
  digitalWrite(IN2_L, velIzq >= 0 ? LOW  : HIGH);
  digitalWrite(IN1_R, velDer >= 0 ? HIGH : LOW);
  digitalWrite(IN2_R, velDer >= 0 ? LOW  : HIGH);
}