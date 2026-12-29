/* 只模拟应用层访问的寄存器和 HAL 边界，调度、诊断与喂狗均运行应用源码。 */
typedef struct { uint32_t IDR, BSRR, MODER, OTYPER, ODR; } GPIO_TypeDef;
typedef struct { uint32_t Pin, Mode, Pull, Speed; } GPIO_InitTypeDef;
typedef struct { uint32_t CSR, APB2RSTR, APB2ENR, AHB1ENR; } RCC_TypeDef;
typedef struct { uint32_t SR, DR, BRR; } USART_TypeDef;
typedef struct { uint32_t OPTCR; } FLASH_TypeDef;
typedef struct {
    int Instance;
    struct { uint32_t Prescaler, Reload; } Init;
} IWDG_HandleTypeDef;

extern TIM_HandleTypeDef htim2;
extern GPIO_TypeDef port_a, port_b;
extern RCC_TypeDef rcc;
extern USART_TypeDef serial;
extern FLASH_TypeDef flash;
extern uint32_t millis, irq_mask;

#define TIM2 (&htim2)
#define TIM_SR_UIF 1u
#define TIM_FLAG_UPDATE TIM_SR_UIF
#define TIM2_IRQn 28
#define GPIOA (&port_a)
#define GPIOB (&port_b)
#define GPIO_PIN_8 (1u << 8)
#define GPIO_PIN_9 (1u << 9)
#define RPWM_Pin GPIO_PIN_8
#define LPWM_Pin GPIO_PIN_9
#define GPIO_PIN_0 1u
#define GPIO_PIN_12 (1u << 12)
#define HX1_SCK_Pin GPIO_PIN_0
#define HX2_SCK_Pin GPIO_PIN_12
#define GPIO_MODE_OUTPUT_PP 1
#define GPIO_NOPULL 0
#define GPIO_SPEED_FREQ_LOW 0
#define RCC (&rcc)
#define RCC_APB2RSTR_TIM1RST 1u
#define RCC_CSR_IWDGRSTF (1u << 29)
#define FLASH (&flash)
#define FLASH_OPTCR_WDG_SW (1u << 5)
#define IWDG 1
#define IWDG_PRESCALER_32 3u
#define USART2 (&serial)
#define USART_SR_ORE 8u
#define USART_SR_NE 4u
#define USART_SR_FE 2u
#define USART_SR_PE 1u
#define USART_SR_RXNE 32u
#define USART_SR_TXE 128u
#define __HAL_RCC_TIM1_FORCE_RESET() (rcc.APB2RSTR |= RCC_APB2RSTR_TIM1RST)
#define __HAL_RCC_GPIOA_CLK_ENABLE() ((void)0)
#define __HAL_RCC_GPIOB_CLK_ENABLE() ((void)0)
#define __HAL_RCC_CLEAR_RESET_FLAGS() (rcc.CSR = 0)
#define __HAL_TIM_CLEAR_FLAG(t, flag) ((t)->SR &= ~(flag))
#undef __disable_irq
#undef __enable_irq
#define __disable_irq() (irq_mask = 1u)
#define __enable_irq() (irq_mask = 0u)
#define __get_PRIMASK() (irq_mask)
#define __set_PRIMASK(mask) (irq_mask = (mask))
#define HAL_RCC_EnableCSS() ((void)0)
#define HAL_RCC_GetHCLKFreq() 100000000u
#define HAL_RCC_GetPCLK1Freq() 50000000u
#define HAL_RCC_GetPCLK2Freq() 100000000u
#define HAL_GetTick() (millis)

#ifdef TEST_TIM1
typedef struct {
    uint32_t CR1, CR2, SMCR, DIER, SR, EGR, CCMR1, CCER, BDTR;
    uint32_t PSC, ARR, RCR, CCR1, CCR2;
} TIM_TypeDef;
extern TIM_TypeDef timer1;
#define TIM1 (&timer1)
#define RCC_APB2ENR_TIM1EN 1u
#define RCC_AHB1ENR_GPIOAEN 1u
#define TIM_CR1_CEN 1u
#define TIM_CR1_UDIS 2u
#define TIM_CR1_URS 4u
#define TIM_CR1_ARPE 128u
#define TIM_EGR_UG 1u
#define TIM_CCMR1_OC1PE (1u << 3)
#define TIM_CCMR1_OC1M_1 (1u << 5)
#define TIM_CCMR1_OC1M_2 (1u << 6)
#define TIM_CCMR1_OC2PE (1u << 11)
#define TIM_CCMR1_OC2M_1 (1u << 13)
#define TIM_CCMR1_OC2M_2 (1u << 14)
#define GPIO_MODER_MODER8 (3u << 16)
#define GPIO_MODER_MODER9 (3u << 18)
#define GPIO_MODER_MODER8_0 (1u << 16)
#define GPIO_MODER_MODER9_0 (1u << 18)
#define __HAL_RCC_TIM1_CLK_ENABLE() (rcc.APB2ENR |= RCC_APB2ENR_TIM1EN)
#define __HAL_RCC_TIM1_RELEASE_RESET() (rcc.APB2RSTR &= ~RCC_APB2RSTR_TIM1RST)
#undef __HAL_RCC_GPIOA_CLK_ENABLE
#define __HAL_RCC_GPIOA_CLK_ENABLE() (rcc.AHB1ENR |= RCC_AHB1ENR_GPIOAEN)
#undef __HAL_RCC_TIM1_FORCE_RESET
void reset_tim1(void);
#define __HAL_RCC_TIM1_FORCE_RESET() reset_tim1()
#endif

void HAL_GPIO_Init(GPIO_TypeDef *port, GPIO_InitTypeDef *pins);
int HAL_TIM_Base_Start(TIM_HandleTypeDef *timer);
int HAL_TIM_Base_Start_IT(TIM_HandleTypeDef *timer);
int HAL_IWDG_Init(IWDG_HandleTypeDef *wd);
int HAL_IWDG_Refresh(IWDG_HandleTypeDef *wd);
