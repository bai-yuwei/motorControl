/* 仅供主机外设测试使用，替代 CubeMX 生成的 main.h。 */
#ifndef TEST_MAIN_H
#define TEST_MAIN_H

#include <stdint.h>
#include <stdbool.h>
#ifdef STM32F411xE
#error "目标机不得使用主机测试外设"
#endif

typedef struct { uint32_t CNT, ARR, PSC, SMCR, SR, CR1, CR2, CCR2, CCMR1, CCER; } TIM_HandleTypeDef;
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

#if defined(TEST_APP)
#include "app_hal.h"
#elif defined(F411_SENSORS)
typedef struct { uint32_t remaining; } DMA_HandleTypeDef;
typedef struct {
    struct { uint32_t NbrOfConversion, ExternalTrigConv, ExternalTrigConvEdge; } Init;
    DMA_HandleTypeDef *DMA_Handle;
} ADC_HandleTypeDef;
typedef struct { uint32_t IMR, PR; } EXTI_TypeDef;
extern EXTI_TypeDef fake_exti;
extern TIM_HandleTypeDef htim2;
extern ADC_HandleTypeDef hadc1;
extern uint32_t irq_mask;
#define EXTI (&fake_exti)
#define TIM2 (&htim2)
#define TIM_SR_UIF 1u
#define TIM_CR1_CEN 1u
#define TIM_CCMR1_OC2PE (1u << 11)
#define ADC_EXTERNALTRIGCONVEDGE_RISING 1u
#define TIM_CR2_MMS 0x70u
#define TIM_TRGO_UPDATE 0x20u
#define TIM_CCMR1_CC2S (3u << 8)
#define TIM_CCMR1_OC2M (7u << 12)
#define TIM_CCER_CC2E (1u << 4)
#define ADC_EXTERNALTRIGCONV_T2_CC2 3u
#define HX1_DT_Pin (1u << 1)
#define HX2_DT_Pin (1u << 13)
#define HX1_SCK_Pin (1u << 0)
#define HX2_SCK_Pin (1u << 12)
#define GPIOB 1
#define GPIO_PIN_SET 1
#define GPIO_PIN_RESET 0
#define __ALIGNED(n) __attribute__((aligned(n)))
#define __HAL_DMA_GET_COUNTER(dma) ((dma)->remaining)
#define __HAL_GPIO_EXTI_CLEAR_IT(pin) (EXTI->PR &= ~(uint32_t)(pin))
#define __NOP() ((void)0)
#undef __disable_irq
#undef __enable_irq
#define __disable_irq() (irq_mask = 1u)
#define __enable_irq() (irq_mask = 0u)
#define __get_PRIMASK() (irq_mask)
void restore_interrupts(uint32_t mask);
#define __set_PRIMASK(mask) restore_interrupts(mask)
int HAL_GPIO_ReadPin(int port, uint16_t pin);
void HAL_GPIO_WritePin(int port, uint16_t pin, int value);
int HAL_ADC_Start_DMA(ADC_HandleTypeDef *handle, uint32_t *buf, uint32_t size);
void HAL_GPIO_EXTI_Callback(uint16_t pin);
void HAL_ADC_ConvHalfCpltCallback(ADC_HandleTypeDef *handle);
void HAL_ADC_ConvCpltCallback(ADC_HandleTypeDef *handle);
void HAL_ADC_ErrorCallback(ADC_HandleTypeDef *handle);
#endif

#endif
