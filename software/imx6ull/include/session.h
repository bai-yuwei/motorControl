#ifndef IMX6ULL_SESSION_H
#define IMX6ULL_SESSION_H

#include "protocol.h"

typedef enum {
    IMX6ULL_SESSION_DISCONNECTED = 0,
    IMX6ULL_SESSION_STANDBY = 1,
    IMX6ULL_SESSION_AUTHORIZED = 2,
    IMX6ULL_SESSION_FAULT = 3
} imx6ull_session_state;

typedef enum {
    IMX6ULL_SEQUENCE_ACCEPT = 0,
    IMX6ULL_SEQUENCE_REPLAY = 1,
    IMX6ULL_SEQUENCE_BAD_SESSION = 2,
    IMX6ULL_SEQUENCE_GAP = 3
} imx6ull_sequence_result;

typedef struct {
    imx6ull_session_state state;
    uint32_t session_id;
    uint32_t expected_sequence;
    uint32_t last_sequence;
    uint8_t has_last_request;
    uint8_t has_authority;
} imx6ull_session;

void imx6ull_session_init(imx6ull_session *session);
int imx6ull_session_accept_hello(imx6ull_session *session, const imx6ull_frame *request);
imx6ull_sequence_result imx6ull_session_accept_request(imx6ull_session *session,
                                                       const imx6ull_frame *request);
void imx6ull_session_disconnect(imx6ull_session *session);
void imx6ull_session_stop(imx6ull_session *session);
int imx6ull_session_authorize(imx6ull_session *session);

#endif
