#include "tim1_preload.h"
#include "main.h"

#define PINS (GPIO_PIN_8 | GPIO_PIN_9)
#define COUNT_MODE (TIM_CR1_ARPE | TIM_CR1_URS)
#define PWM_MODE (TIM_CCMR1_OC1M_2 | TIM_CCMR1_OC1M_1 | TIM_CCMR1_OC1PE | \
                  TIM_CCMR1_OC2M_2 | TIM_CCMR1_OC2M_1 | TIM_CCMR1_OC2PE)

/* 检查 PA8、PA9 时钟、推挽模式、输出锁存与电平，全部满足禁能条件返回真。 */
static bool pins_low(void)
{
    return (RCC->AHB1ENR & RCC_AHB1ENR_GPIOAEN) &&
           (GPIOA->MODER & (GPIO_MODER_MODER8 | GPIO_MODER_MODER9)) ==
               (GPIO_MODER_MODER8_0 | GPIO_MODER_MODER9_0) &&
           !((GPIOA->OTYPER | GPIOA->ODR | GPIOA->IDR) & PINS);
}

/* 先将 TIM1 保持在复位并拉低输出锁存，再丢弃实例 p 的所有待确认数据。 */
void tim1_preload_stop(tim1_preload *p)
{
    __HAL_RCC_TIM1_FORCE_RESET();
    __HAL_RCC_GPIOA_CLK_ENABLE();
    GPIOA->BSRR = (uint32_t)PINS << 16;
    *p = (tim1_preload){0};
}

/* 请求或配置失效时立即停止 p，统一返回失败。 */
static bool reject(tim1_preload *p)
{
    tim1_preload_stop(p);
    return false;
}

/* 比对实例 p 与硬件配置及预装载计数。禁用通道、主输出、自动使能和中断。 */
static bool valid(const tim1_preload *p)
{
    return p->running && pins_low() && (RCC->APB2ENR & RCC_APB2ENR_TIM1EN) &&
           !(RCC->APB2RSTR & RCC_APB2RSTR_TIM1RST) &&
           TIM1->CCER == 0 && TIM1->BDTR == 0 && TIM1->DIER == 0 &&
           TIM1->CR1 == (COUNT_MODE | TIM_CR1_CEN) && TIM1->CR2 == 0 &&
           TIM1->SMCR == 0 && TIM1->CCMR1 == PWM_MODE && TIM1->PSC == 0 &&
           TIM1->ARR == TIM1_PERIOD_COUNTS - 1u && TIM1->RCR == 0 &&
           TIM1->CCR1 == p->right && TIM1->CCR2 == p->left;
}

/* 仅从外设复位启动 p，seq 为首个非零请求序号。成功只表示已启动计数。 */
bool tim1_preload_start(tim1_preload *p, uint32_t seq)
{
    if (!seq || p->running || !(RCC->APB2RSTR & RCC_APB2RSTR_TIM1RST) ||
        !pins_low() || HAL_RCC_GetPCLK2Freq() != 100000000u) {
        return reject(p);
    }
    __HAL_RCC_TIM1_CLK_ENABLE();
    __HAL_RCC_TIM1_RELEASE_RESET();
    TIM1->CR1 = COUNT_MODE;
    TIM1->PSC = 0;
    TIM1->ARR = TIM1_PERIOD_COUNTS - 1u;
    TIM1->RCR = 0;
    TIM1->CCMR1 = PWM_MODE;
    TIM1->CCR1 = 0;
    TIM1->CCR2 = 0;
    /* UG 仅装入初值。URS 限定 UIF 来源，启动后必须另等自然溢出。 */
    TIM1->EGR = TIM_EGR_UG;
    TIM1->SR = 0;
    TIM1->CR1 = COUNT_MODE | TIM_CR1_CEN;
    *p = (tim1_preload){.zero_seq = seq, .running = true};
    return valid(p) || reject(p);
}

/* 核对实例 p 与引脚。返回真表示检查通过，只有 zero_ack 匹配才确认双零更新。 */
bool tim1_preload_poll(tim1_preload *p)
{
    if (!valid(p)) {
        return reject(p);
    }
    if (!p->right && !p->left && (TIM1->SR & TIM_SR_UIF)) {
        p->zero_ack = p->zero_seq;
    }
    return true;
}

/* 暂停更新而不停止计数，成对提交 CH1/CH2 计数；清旧标志后等自然溢出。 */
static bool write_pair(tim1_preload *p, uint16_t right, uint16_t left)
{
    TIM1->CR1 |= TIM_CR1_UDIS;
    TIM1->CCR1 = right;
    TIM1->CCR2 = left;
    TIM1->SR = 0;
    TIM1->CR1 &= ~TIM_CR1_UDIS;
    p->right = right;
    p->left = left;
    p->zero_ack = 0;
    return valid(p) || reject(p);
}

/* 为 p 提交下一序号 seq 的双零。重复请求保留已有更新与回执，成功返回真。 */
bool tim1_preload_zero(tim1_preload *p, uint32_t seq)
{
    if (!valid(p) || !seq) {
        return reject(p);
    }
    const bool zero = !p->right && !p->left;
    if (zero && seq == p->zero_seq) {
        return true;
    }
    const uint32_t next = p->zero_seq == UINT32_MAX ? 1u : p->zero_seq + 1u;
    if (seq != next || (zero && !p->zero_ack)) {
        return reject(p);
    }
    p->zero_seq = seq;
    return write_pair(p, 0, 0);
}

/* 离线提交 seq 对应的单向比较计数，首对需确认双零，后续只允许已更新的同向续写。 */
bool tim1_preload_stage(tim1_preload *p, uint32_t seq, uint16_t right, uint16_t left)
{
    if (!valid(p) || !seq || seq != p->zero_seq || ((right == 0) == (left == 0)) ||
        right > TIM1_PERIOD_COUNTS || left > TIM1_PERIOD_COUNTS ||
        (p->right && left) || (p->left && right)) {
        return reject(p);
    }
    if (p->right || p->left) {
        if (!(TIM1->SR & TIM_SR_UIF)) {
            return reject(p);
        }
    } else if (p->zero_ack != seq) {
        return reject(p);
    }
    return write_pair(p, right, left);
}
