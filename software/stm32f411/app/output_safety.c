#include "output_safety.h"
#include "main.h"
#ifdef F411_SENSORS
#include "sensors.h"
#endif
#ifdef F411_TIM1_ZERO
#include "tim1_preload.h"
static tim1_preload zero_timer;
#endif

#define PWM_PINS (RPWM_Pin | LPWM_Pin)
#define SCK_PINS (HX1_SCK_Pin | HX2_SCK_Pin)

typedef char check_rev_b_pins[(RPWM_Pin == GPIO_PIN_8 && LPWM_Pin == GPIO_PIN_9 &&
                               HX1_SCK_Pin == GPIO_PIN_0 && HX2_SCK_Pin == GPIO_PIN_12) ? 1 : -1];

/* 在 HAL 和晶振初始化前锁住 TIM1，先清输出锁存器再切换到推挽输出。 */
void output_safety_init(void)
{
    __HAL_RCC_TIM1_FORCE_RESET();
    __HAL_RCC_GPIOA_CLK_ENABLE();
    __HAL_RCC_GPIOB_CLK_ENABLE();
    GPIOA->BSRR = (uint32_t)PWM_PINS << 16;
    GPIOB->BSRR = (uint32_t)SCK_PINS << 16;
    GPIO_InitTypeDef pins = { .Pin = PWM_PINS, .Mode = GPIO_MODE_OUTPUT_PP,
                              .Pull = GPIO_NOPULL, .Speed = GPIO_SPEED_FREQ_LOW };
    HAL_GPIO_Init(GPIOA, &pins);
    pins.Pin = SCK_PINS;
    HAL_GPIO_Init(GPIOB, &pins);
}

/* 检查四路引脚和 TIM1 隔离状态。仅双零诊断允许内部计数，全部安全返回真。 */
bool outputs_low(void)
{
#ifdef F411_TIM1_ZERO
    if (zero_timer.running) {
        return tim1_preload_poll(&zero_timer) && (GPIOB->IDR & SCK_PINS) == 0u;
    }
#endif
    return (RCC->APB2RSTR & RCC_APB2RSTR_TIM1RST) != 0u &&
           (GPIOA->IDR & PWM_PINS) == 0u && (GPIOB->IDR & SCK_PINS) == 0u;
}

/* 每条故障路径当场保持 TIM1 复位并清空输出锁存器，不依赖下一次中断。 */
void force_outputs_low(void)
{
#ifdef F411_TIM1_ZERO
    tim1_preload_stop(&zero_timer);
#else
    __HAL_RCC_TIM1_FORCE_RESET();
    GPIOA->BSRR = (uint32_t)PWM_PINS << 16;
#endif
    GPIOB->BSRR = (uint32_t)SCK_PINS << 16;
#ifdef F411_SENSORS
    sensors_inhibit();
#endif
}

#ifdef F411_TIM1_ZERO
/* 仅在 TIM5 启动后启动内部双零计数，成功返回真。 */
bool output_zero_start(void)
{
    return tim1_preload_start(&zero_timer, 1u);
}

/* 每毫秒核对上次双零更新，再提交下一次。异常按时间戳 now_us（µs）锁存到 stats。 */
void output_zero_tick(volatile diagnostic *stats, uint32_t now_us)
{
    if (stats->state == STANDBY) {
        const uint32_t seq = zero_timer.zero_seq;
        if (!seq || zero_timer.zero_ack != seq) {
            diag_fail(stats, TICK_LOST, now_us);
        } else if (!tim1_preload_zero(&zero_timer, seq == UINT32_MAX ? 1u : seq + 1u)) {
            diag_fail(stats, OUTPUT_HIGH, now_us);
        }
    }
}
#endif
