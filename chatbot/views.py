from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status

from .bcbai import (
    send_message,
)

from rest_framework.permissions import AllowAny


# from deepface import DeepFace


class ChatMessageView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        # Extract question from request data
        question = request.data.get("question")
        if not question:
            return Response(
                {"error": "Question is required"}, status=status.HTTP_400_BAD_REQUEST
            )

        # Get or create a unique session_key
        session_key = request.session.session_key
        if not session_key:
            request.session.create()
            session_key = request.session.session_key

        # Call send_message directly; it now handles intent detection and response generation
        try:
            answer = send_message(question, session_key)
            return Response({
                "status": "success",
                "reply": answer
            })
        except Exception as e:
            return Response(
                {"error": f"Error processing question: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
