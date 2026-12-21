#include "encoder_port.h"
#include "main.h"

extern TIM_HandleTypeDef htim3;
extern I2C_HandleTypeDef hi2c1;

static hall_tracker motor;
static as_reader joint;
static volatile as_event completion;
static uint8_t frame[3];
static volatile as_snapshot published;
static volatile encoder_snapshot latest;
static bool bus_enabled;

/* 只启动输入捕获。TIM3 四倍频、I²C1 标准模式由 CubeMX 初始化。 */
bool encoder_start(void)
{
    bus_enabled = TIM3->ARR == UINT16_MAX && TIM3->PSC == 0u &&
                  (TIM3->SMCR & TIM_SMCR_SMS) == TIM_ENCODERMODE_TI12 &&
                  hi2c1.Init.ClockSpeed == 100000u &&
                  HAL_TIM_Encoder_Start(&htim3, TIM_CHANNEL_ALL) == HAL_OK;
    return bus_enabled;
}

/* 仅在 TIM2 节拍内调用，时间单位 µs。原码诊断只排除方向不确定的半圈差。 */
void encoder_tick(uint32_t now_us)
{
    hall_update(&motor, (uint16_t)TIM3->CNT, now_us, INT16_MAX);
    encoder_snapshot s = { motor.data, published };
    s.joint.angle.valid = sample_fresh(&s.joint.angle, now_us, AS_MAX_AGE_US);
    latest = s;
}

/* 由主循环在与调度统计相同的临界区内读取，返回上一拍一致快照。 */
encoder_snapshot encoder_latest(void)
{
    return latest;
}

/* I²C1 完整接收后才将缓冲区交还主循环。 */
void HAL_I2C_MemRxCpltCallback(I2C_HandleTypeDef *bus)
{
    if (bus == &hi2c1) {
        __DMB();
        completion = AS_DONE;
    }
}

/* 记录 I²C1 传输失败类型。错误恢复留给主循环。 */
void HAL_I2C_ErrorCallback(I2C_HandleTypeDef *bus)
{
    if (bus == &hi2c1) {
        completion = (bus->ErrorCode & HAL_I2C_ERROR_AF) ? AS_NACK : AS_BUS_ERROR;
    }
}

/* 主循环取消未完成的读，清除挂起的事件后才能复用缓冲区。禁止主动翻转总线引脚。 */
static void reset_bus(void)
{
    HAL_NVIC_DisableIRQ(I2C1_EV_IRQn);
    HAL_NVIC_DisableIRQ(I2C1_ER_IRQn);
    __HAL_RCC_I2C1_FORCE_RESET();
    __HAL_RCC_I2C1_RELEASE_RESET();
    HAL_NVIC_ClearPendingIRQ(I2C1_EV_IRQn);
    HAL_NVIC_ClearPendingIRQ(I2C1_ER_IRQn);
    completion = AS_WAIT;
    if (HAL_I2C_DeInit(&hi2c1) != HAL_OK ||
        joint.data.consecutive >= AS_MAX_FAILURES || HAL_I2C_Init(&hi2c1) != HAL_OK) {
        bus_enabled = false;
    }
}

/* 主循环推进一次异步读取。TIM2 不等待 I²C，错误后霍尔计数继续独立运行。 */
void encoder_poll(void)
{
    if (!bus_enabled) {
        return;
    }
    const as_event event = completion;
    __DMB();
    const uint32_t now = TIM5->CNT;
    const bool valid = joint.data.angle.valid;
    const as_action action = as_step(&joint, now, event, frame);
    if (valid != joint.data.angle.valid || event != AS_WAIT || action == AS_RESET) {
        __disable_irq();
        published = joint.data;
        __enable_irq();
    }
    if (action == AS_READ) {
        /* 先查 BUSY，避开 HAL 在已知总线占用时的启动等待。地址只在 HAL 边界左移。 */
        if (__HAL_I2C_GET_FLAG(&hi2c1, I2C_FLAG_BUSY) ||
            HAL_I2C_Mem_Read_IT(&hi2c1, AS_ADDRESS << 1, AS_STATUS_REG,
                                I2C_MEMADD_SIZE_8BIT, frame, sizeof frame) != HAL_OK) {
            completion = AS_BUS_ERROR;
        }
    } else if (event != AS_WAIT || action == AS_RESET) {
        completion = AS_WAIT;
        if (action == AS_RESET) {
            reset_bus();
        }
    }
}
