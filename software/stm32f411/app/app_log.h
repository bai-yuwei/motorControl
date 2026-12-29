#ifndef APP_LOG_H
#define APP_LOG_H

#include "step_log.h"

/* 按从旧到新的索引复制单拍，越界返回 false。多次读取间可用拍号检查覆盖。 */
bool app_log_read(uint16_t index, step_log_record *out);

#endif
