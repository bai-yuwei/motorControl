/* 仅供主机测试编译 encoder_port.c，替代 CubeMX 生成的 main.h。 */
#ifndef TEST_MAIN_H
#define TEST_MAIN_H

#include <stdint.h>
#include <stdbool.h>
#ifdef STM32F411xE
#error "目标机不得使用主机测试外设"
#endif

typedef struct { uint32_t CNT, ARR, PSC, SMCR; } TIM_HandleTypeDef;
typedef struct {
    struct { uint32_t ClockSpeed; } Init;
    uint32_t ErrorCode;
    bool busy;
} I2C_HandleTypeDef;

extern TIM_HandleTypeDef htim3, htim5;
extern I2C_HandleTypeDef hi2c1;

#define TIM3 (&htim3)
#define TIM5 (&htim5)
#define TIM_SMCR_SMS 7u
#define TIM_ENCODERMODE_TI12 3u
#define TIM_CHANNEL_ALL 0x3cu
#define HAL_I2C_ERROR_AF 4u
#define I2C_FLAG_BUSY 2u
#define I2C_MEMADD_SIZE_8BIT 1u
#define I2C1_EV_IRQn 31
#define I2C1_ER_IRQn 32
#define HAL_OK 0
#define __HAL_I2C_GET_FLAG(bus, flag) ((bus)->busy)
#define __HAL_RCC_I2C1_FORCE_RESET() ((void)0)
#define __HAL_RCC_I2C1_RELEASE_RESET() ((void)0)
#define __DMB() ((void)0)
#define __disable_irq() ((void)0)
#define __enable_irq() ((void)0)

void HAL_NVIC_DisableIRQ(int irq);
void HAL_NVIC_ClearPendingIRQ(int irq);
int HAL_TIM_Encoder_Start(TIM_HandleTypeDef *timer, uint32_t channels);
int HAL_I2C_Mem_Read_IT(I2C_HandleTypeDef *bus, uint16_t addr, uint16_t reg,
                        uint16_t width, uint8_t *buf, uint16_t size);
void HAL_I2C_MemRxCpltCallback(I2C_HandleTypeDef *bus);
void HAL_I2C_ErrorCallback(I2C_HandleTypeDef *bus);
int HAL_I2C_DeInit(I2C_HandleTypeDef *bus);
int HAL_I2C_Init(I2C_HandleTypeDef *bus);

#endif
