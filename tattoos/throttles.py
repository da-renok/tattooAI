from rest_framework.throttling import UserRateThrottle


class SketchCreateThrottle(UserRateThrottle):
    scope = "sketch_create"
