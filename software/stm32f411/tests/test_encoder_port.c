#include "main.h"
#include "encoder_port.h"
#include "unity.h"

TIM_HandleTypeDef htim3 = {.ARR = UINT16_MAX, .SMCR = TIM_ENCODERMODE_TI12};
TIM_HandleTypeDef htim5;
I2C_HandleTypeDef hi2c1 = {.Init = {.ClockSpeed = 100000u}};
static uint8_t *rx;
static unsigned reads, resets, restarts, disabled, cleared;

/* 整轮仿真使用同一上电状态。 */
void setUp(void) {}
void tearDown(void) {}

/* 分别记录被屏蔽和清除挂起的中断号。 */
void HAL_NVIC_DisableIRQ(int irq)
{
    disabled |= irq == I2C1_EV_IRQn ? 1u : 2u;
}

void HAL_NVIC_ClearPendingIRQ(int irq)
{
    cleared |= irq == I2C1_EV_IRQn ? 1u : 2u;
}

/* 仅接受 TIM3 两通道同时启动，返回模拟 HAL 状态。 */
int HAL_TIM_Encoder_Start(TIM_HandleTypeDef *timer, uint32_t channels)
{
    return timer == TIM3 && channels == TIM_CHANNEL_ALL ? HAL_OK : 1;
}

/* 检查 HAL 地址、寄存器和帧长度，只保存缓冲地址，模拟稍后才到的中断。 */
int HAL_I2C_Mem_Read_IT(I2C_HandleTypeDef *bus, uint16_t addr, uint16_t reg,
                        uint16_t width, uint8_t *buf, uint16_t size)
{
    if (bus != &hi2c1 || addr != 0x6c || reg != 0x0b ||
        width != I2C_MEMADD_SIZE_8BIT || size != 3 || rx != NULL) {
        return 1;
    }
    reads++;
    rx = buf;
    return HAL_OK;
}

/* 记录中断是否已经隔离，模拟取消旧缓冲，返回模拟 HAL 状态。 */
int HAL_I2C_DeInit(I2C_HandleTypeDef *bus)
{
    if (bus != &hi2c1 || disabled != 3 || cleared != 3) {
        return 1;
    }
    disabled = cleared = 0;
    resets++;
    rx = NULL;
    return HAL_OK;
}

/* 记录 I²C 重启次数，返回模拟 HAL 状态。 */
int HAL_I2C_Init(I2C_HandleTypeDef *bus)
{
    restarts++;
    bus->ErrorCode = 0;
    return HAL_OK;
}

/* 主循环与节拍交错，覆盖半帧、无关中断、超时、繁忙和失败次数耗尽。 */
static void test_async_port(void)
{
    htim3.SMCR = 1;
    TEST_ASSERT_FALSE(encoder_start());
    htim3.SMCR = TIM_ENCODERMODE_TI12;
    TEST_ASSERT_TRUE(encoder_start());
    encoder_poll();
    TEST_ASSERT_NOT_NULL(rx);
    rx[0] = 0x20;
    rx[1] = 0x0f;
    I2C_HandleTypeDef other = {0};
    HAL_I2C_MemRxCpltCallback(&other);
    encoder_poll();
    encoder_tick(100);
    TEST_ASSERT_FALSE(encoder_latest().joint.angle.valid);
    rx[2] = 0xfe;
    rx = NULL;
    htim5.CNT = 650;
    HAL_I2C_MemRxCpltCallback(&hi2c1);
    encoder_poll();
    htim3.CNT = 3;
    encoder_tick(1000);
    encoder_snapshot s = encoder_latest();
    TEST_ASSERT_EQUAL_INT32(4094, s.joint.angle.raw);
    TEST_ASSERT_TRUE(s.joint.angle.valid);
    TEST_ASSERT_EQUAL_INT32(3, s.hall.total);

    htim5.CNT = 4000;
    encoder_poll();
    TEST_ASSERT_EQUAL_UINT32(2, reads);
    hi2c1.ErrorCode = HAL_I2C_ERROR_AF;
    HAL_I2C_ErrorCallback(&hi2c1);
    encoder_poll();
    encoder_tick(4100);
    s = encoder_latest();
    TEST_ASSERT_EQUAL_INT(AS_NACK, s.joint.last_error);
    TEST_ASSERT_FALSE(s.joint.angle.valid);

    htim5.CNT = 8000;
    encoder_poll();
    TEST_ASSERT_NOT_NULL(rx);
    htim5.CNT = 10000;
    encoder_poll();
    encoder_tick(10000);
    TEST_ASSERT_EQUAL_INT(AS_TIMEOUT, encoder_latest().joint.last_error);
    TEST_ASSERT_NULL(rx);
    hi2c1.busy = true;
    htim5.CNT = 12000;
    encoder_poll();
    encoder_poll();
    hi2c1.busy = false;
    htim5.CNT = 16000;
    encoder_poll();
    htim3.CNT = 5;
    encoder_tick(16000);
    s = encoder_latest();
    TEST_ASSERT_EQUAL_INT(AS_BUS_ERROR, s.joint.last_error);
    TEST_ASSERT_EQUAL_UINT32(3, s.joint.errors);
    TEST_ASSERT_EQUAL_UINT32(1, s.joint.angle.sequence);
    TEST_ASSERT_EQUAL_UINT32(3, reads);
    TEST_ASSERT_EQUAL_UINT32(3, resets);
    TEST_ASSERT_EQUAL_UINT32(2, restarts);
    TEST_ASSERT_EQUAL_INT32(5, s.hall.total);
}

/* 主机测试入口，返回失败数。 */
int main(void)
{
    UNITY_BEGIN();
    RUN_TEST(test_async_port);
    return UNITY_END();
}
