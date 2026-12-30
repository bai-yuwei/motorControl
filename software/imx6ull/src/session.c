#include "session.h"

#include <string.h>

static uint32_t elapsed_ms(const imx6ull_session *session, uint32_t now_ms)
{
    return (uint32_t)(now_ms - session->last_activity_ms);
}

static void append_event(imx6ull_session *session, uint8_t code, uint32_t now_ms,
                         imx6ull_session_state previous_state)
{
    size_t index = (session->event_head + session->event_count) % IMX6ULL_SESSION_EVENT_CAPACITY;
    if (session->event_count == IMX6ULL_SESSION_EVENT_CAPACITY) {
        session->event_head = (session->event_head + 1U) % IMX6ULL_SESSION_EVENT_CAPACITY;
        index = (session->event_head + session->event_count - 1U) % IMX6ULL_SESSION_EVENT_CAPACITY;
    } else {
        session->event_count++;
    }
    session->events[index].time_ms = now_ms;
    session->events[index].session_id = session->session_id;
    session->events[index].code = code;
    session->events[index].previous_state = (uint8_t)previous_state;
    session->events[index].state = (uint8_t)session->state;
    session->events[index].reserved = 0U;
}

void imx6ull_session_init(imx6ull_session *session)
{
    if (session != NULL) {
        memset(session, 0, sizeof(*session));
        session->state = IMX6ULL_SESSION_DISCONNECTED;
    }
}

int imx6ull_session_accept_hello_at(imx6ull_session *session, const imx6ull_frame *request,
                                    uint32_t now_ms)
{
    imx6ull_session_state previous_state;

    if ((session == NULL) || (request == NULL) || (request->type != 0x01U) ||
        (request->session == 0U) || ((request->length != 0U) && (request->length != 12U))) {
        return -1;
    }
    if (request->length == 12U) {
        uint8_t min_version = request->payload[0];
        uint8_t max_version = request->payload[1];
        if ((min_version > IMX6ULL_PROTOCOL_VERSION) || (max_version < IMX6ULL_PROTOCOL_VERSION) ||
            (min_version > max_version)) {
            return -2;
        }
    }
    previous_state = session->state;
    session->session_id = request->session;
    session->expected_sequence = request->sequence + 1U;
    session->last_sequence = request->sequence;
    session->lease_ms = IMX6ULL_SESSION_DEFAULT_LEASE_MS;
    session->last_activity_ms = now_ms;
    session->has_last_request = 1U;
    session->has_authority = 0U;
    session->has_clock = 1U;
    session->has_cached_response = 0U;
    session->state = IMX6ULL_SESSION_STANDBY;
    append_event(session, IMX6ULL_SESSION_EVENT_HELLO, now_ms, previous_state);
    return 0;
}

int imx6ull_session_accept_hello(imx6ull_session *session, const imx6ull_frame *request)
{
    return imx6ull_session_accept_hello_at(session, request, 0U);
}

imx6ull_sequence_result imx6ull_session_accept_request_at(imx6ull_session *session,
                                                          const imx6ull_frame *request,
                                                          uint32_t now_ms)
{
    imx6ull_session_state previous_state;

    if ((session == NULL) || (request == NULL) || (request->session != session->session_id) ||
        (session->state == IMX6ULL_SESSION_DISCONNECTED)) {
        return IMX6ULL_SEQUENCE_BAD_SESSION;
    }
    imx6ull_session_tick(session, now_ms);
    if (session->state == IMX6ULL_SESSION_DISCONNECTED) {
        return IMX6ULL_SEQUENCE_BAD_SESSION;
    }
    if (request->type == 0x03U) {
        imx6ull_session_stop_at(session, now_ms);
        session->last_sequence = request->sequence;
        session->has_last_request = 1U;
        return IMX6ULL_SEQUENCE_ACCEPT;
    }
    if (request->sequence == session->expected_sequence) {
        previous_state = session->state;
        session->last_sequence = request->sequence;
        session->expected_sequence++;
        session->has_last_request = 1U;
        session->last_activity_ms = now_ms;
        if (request->type == 0x06U) {
            if (session->state == IMX6ULL_SESSION_AUTHORIZED) {
                session->has_authority = 1U;
                append_event(session, IMX6ULL_SESSION_EVENT_HEARTBEAT, now_ms, previous_state);
            }
        }
        return IMX6ULL_SEQUENCE_ACCEPT;
    }
    if (session->has_last_request && (request->sequence == session->last_sequence)) {
        append_event(session, IMX6ULL_SESSION_EVENT_REPLAY, now_ms, session->state);
        return IMX6ULL_SEQUENCE_REPLAY;
    }
    append_event(session, IMX6ULL_SESSION_EVENT_SEQUENCE_ERROR, now_ms, session->state);
    return IMX6ULL_SEQUENCE_GAP;
}

imx6ull_sequence_result imx6ull_session_accept_request(imx6ull_session *session,
                                                       const imx6ull_frame *request)
{
    return imx6ull_session_accept_request_at(session, request, 0U);
}

void imx6ull_session_disconnect_at(imx6ull_session *session, uint32_t now_ms)
{
    imx6ull_session_state previous_state;

    if (session != NULL) {
        previous_state = session->state;
        append_event(session, IMX6ULL_SESSION_EVENT_DISCONNECT, now_ms, previous_state);
        session->state = IMX6ULL_SESSION_DISCONNECTED;
        session->session_id = 0U;
        session->expected_sequence = 0U;
        session->has_authority = 0U;
        session->has_clock = 0U;
        session->has_cached_response = 0U;
    }
}

void imx6ull_session_disconnect(imx6ull_session *session)
{
    imx6ull_session_disconnect_at(session, 0U);
}

void imx6ull_session_stop_at(imx6ull_session *session, uint32_t now_ms)
{
    imx6ull_session_state previous_state;

    if (session != NULL) {
        previous_state = session->state;
        session->has_authority = 0U;
        session->lease_ms = 0U;
        if (session->state != IMX6ULL_SESSION_DISCONNECTED) {
            session->state = IMX6ULL_SESSION_STANDBY;
        }
        append_event(session, IMX6ULL_SESSION_EVENT_STOP, now_ms, previous_state);
    }
}

void imx6ull_session_stop(imx6ull_session *session)
{
    imx6ull_session_stop_at(session, 0U);
}

int imx6ull_session_authorize_at(imx6ull_session *session, uint32_t now_ms, uint32_t lease_ms)
{
    if ((session == NULL) || (session->state != IMX6ULL_SESSION_STANDBY) || (lease_ms == 0U)) {
        return -1;
    }
    session->has_authority = 1U;
    session->lease_ms = lease_ms;
    session->last_activity_ms = now_ms;
    session->has_clock = 1U;
    session->state = IMX6ULL_SESSION_AUTHORIZED;
    append_event(session, IMX6ULL_SESSION_EVENT_AUTHORIZED, now_ms, IMX6ULL_SESSION_STANDBY);
    return 0;
}

int imx6ull_session_authorize(imx6ull_session *session)
{
    return imx6ull_session_authorize_at(session, 0U, IMX6ULL_SESSION_DEFAULT_LEASE_MS);
}

int imx6ull_session_heartbeat_at(imx6ull_session *session, uint32_t now_ms)
{
    if ((session == NULL) || (session->state != IMX6ULL_SESSION_AUTHORIZED) ||
        (session->has_clock == 0U) || (session->lease_ms == 0U)) {
        return -1;
    }
    imx6ull_session_tick(session, now_ms);
    if (session->state != IMX6ULL_SESSION_AUTHORIZED) {
        return -2;
    }
    session->last_activity_ms = now_ms;
    append_event(session, IMX6ULL_SESSION_EVENT_HEARTBEAT, now_ms,
                 IMX6ULL_SESSION_AUTHORIZED);
    return 0;
}

void imx6ull_session_tick(imx6ull_session *session, uint32_t now_ms)
{
    imx6ull_session_state previous_state;

    if ((session == NULL) || (session->state != IMX6ULL_SESSION_AUTHORIZED) ||
        (session->has_clock == 0U) || (session->lease_ms == 0U)) {
        return;
    }
    if (elapsed_ms(session, now_ms) >= session->lease_ms) {
        previous_state = session->state;
        session->state = IMX6ULL_SESSION_STANDBY;
        session->has_authority = 0U;
        session->lease_ms = 0U;
        append_event(session, IMX6ULL_SESSION_EVENT_LEASE_EXPIRED, now_ms, previous_state);
    }
}

int imx6ull_session_cache_response(imx6ull_session *session, const imx6ull_frame *request,
                                   const imx6ull_frame *response)
{
    if ((session == NULL) || (request == NULL) || (response == NULL) ||
        (request->session != session->session_id) || (request->session == 0U)) {
        return -1;
    }
    session->cached_request = *request;
    session->cached_response = *response;
    session->has_cached_response = 1U;
    return 0;
}

int imx6ull_session_replay_response(const imx6ull_session *session,
                                    const imx6ull_frame *request, imx6ull_frame *response)
{
    if ((session == NULL) || (request == NULL) || (response == NULL) ||
        (session->has_cached_response == 0U) ||
        (request->session != session->cached_request.session) ||
        (request->sequence != session->cached_request.sequence) ||
        (request->type != session->cached_request.type) ||
        (request->length != session->cached_request.length) ||
        ((request->length > 0U) &&
         (memcmp(request->payload, session->cached_request.payload, request->length) != 0))) {
        return 0;
    }
    *response = session->cached_response;
    return 1;
}

size_t imx6ull_session_event_count(const imx6ull_session *session)
{
    return (session == NULL) ? 0U : session->event_count;
}

size_t imx6ull_session_read_events(const imx6ull_session *session, imx6ull_session_event *events,
                                   size_t capacity)
{
    size_t index;
    size_t count;

    if ((session == NULL) || (events == NULL) || (capacity == 0U)) {
        return 0U;
    }
    count = session->event_count;
    if (count > capacity) {
        count = capacity;
    }
    for (index = 0U; index < count; ++index) {
        size_t source = (session->event_head + index) % IMX6ULL_SESSION_EVENT_CAPACITY;
        events[index] = session->events[source];
    }
    return count;
}
