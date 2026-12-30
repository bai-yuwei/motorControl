#ifndef IMX6ULL_SESSION_H
#define IMX6ULL_SESSION_H

#include "protocol.h"

#include <stddef.h>

#define IMX6ULL_SESSION_DEFAULT_LEASE_MS ((uint32_t)250U)
#define IMX6ULL_SESSION_EVENT_CAPACITY ((size_t)32U)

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

typedef enum {
    IMX6ULL_SESSION_EVENT_HELLO = 1,
    IMX6ULL_SESSION_EVENT_STOP = 2,
    IMX6ULL_SESSION_EVENT_DISCONNECT = 3,
    IMX6ULL_SESSION_EVENT_AUTHORIZED = 4,
    IMX6ULL_SESSION_EVENT_HEARTBEAT = 5,
    IMX6ULL_SESSION_EVENT_LEASE_EXPIRED = 6,
    IMX6ULL_SESSION_EVENT_REPLAY = 7,
    IMX6ULL_SESSION_EVENT_SEQUENCE_ERROR = 8
} imx6ull_session_event_code;

typedef struct {
    uint32_t time_ms;
    uint32_t session_id;
    uint8_t code;
    uint8_t previous_state;
    uint8_t state;
    uint8_t reserved;
} imx6ull_session_event;

typedef struct {
    imx6ull_session_state state;
    uint32_t session_id;
    uint32_t expected_sequence;
    uint32_t last_sequence;
    uint32_t lease_ms;
    uint32_t last_activity_ms;
    uint8_t has_last_request;
    uint8_t has_authority;
    uint8_t has_clock;
    uint8_t has_cached_response;
    imx6ull_frame cached_request;
    imx6ull_frame cached_response;
    imx6ull_session_event events[IMX6ULL_SESSION_EVENT_CAPACITY];
    size_t event_head;
    size_t event_count;
} imx6ull_session;

void imx6ull_session_init(imx6ull_session *session);
int imx6ull_session_accept_hello(imx6ull_session *session, const imx6ull_frame *request);
int imx6ull_session_accept_hello_at(imx6ull_session *session, const imx6ull_frame *request,
                                    uint32_t now_ms);
imx6ull_sequence_result imx6ull_session_accept_request(imx6ull_session *session,
                                                       const imx6ull_frame *request);
imx6ull_sequence_result imx6ull_session_accept_request_at(imx6ull_session *session,
                                                          const imx6ull_frame *request,
                                                          uint32_t now_ms);
void imx6ull_session_disconnect(imx6ull_session *session);
void imx6ull_session_disconnect_at(imx6ull_session *session, uint32_t now_ms);
void imx6ull_session_stop(imx6ull_session *session);
void imx6ull_session_stop_at(imx6ull_session *session, uint32_t now_ms);
int imx6ull_session_authorize(imx6ull_session *session);
int imx6ull_session_authorize_at(imx6ull_session *session, uint32_t now_ms,
                                 uint32_t lease_ms);
int imx6ull_session_heartbeat_at(imx6ull_session *session, uint32_t now_ms);
void imx6ull_session_tick(imx6ull_session *session, uint32_t now_ms);
int imx6ull_session_cache_response(imx6ull_session *session, const imx6ull_frame *request,
                                   const imx6ull_frame *response);
int imx6ull_session_replay_response(const imx6ull_session *session,
                                    const imx6ull_frame *request, imx6ull_frame *response);
size_t imx6ull_session_event_count(const imx6ull_session *session);
size_t imx6ull_session_read_events(const imx6ull_session *session, imx6ull_session_event *events,
                                   size_t capacity);

#endif
