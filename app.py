from flask import (
    Flask,
    request,
    jsonify,
    render_template,
    session,
    redirect,
    url_for,
    Response,
)
from flask_cors import CORS
from twilio.twiml.messaging_response import MessagingResponse
from database import db, init_db, Report, ChatMessage, User
from whatsapp_bot import handle_whatsapp_message, get_statistics
from therapy_service import ChengeTherapyService
from admin_routes import admin_bp
import os
from datetime import datetime
from sqlalchemy import func

import csv
import io

# Get the directory where this script is located
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TEMPLATE_DIR = os.path.join(BASE_DIR, "templates")

app = Flask(__name__, template_folder=TEMPLATE_DIR)
app.config["SECRET_KEY"] = os.environ.get(
    "SECRET_KEY", "your-secret-key-change-in-production"
)
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///therapy_bot.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

CORS(app)
db.init_app(app)

# Initialize database
with app.app_context():
    init_db()

# Initialize therapy service (kept for future use if needed)
therapy_service = ChengeTherapyService()

# Register admin blueprint
app.register_blueprint(admin_bp, url_prefix="/admin")


@app.route("/")
def index():
    return render_template("therapy.html")


# Health check endpoint
@app.route("/health", methods=["GET"])
def health_check():
    return jsonify({"status": "ok", "message": "Flask app is running"}), 200


# WhatsApp webhook endpoint
@app.route("/whatsapp", methods=["POST"])
def whatsapp_webhook():
    try:
        incoming_msg = request.values.get("Body", "") or ""
        incoming_msg_stripped = incoming_msg.strip() if incoming_msg else ""
        from_number = request.values.get("From", "")

        print(
            f"Received WhatsApp message from {from_number}: {incoming_msg_stripped[:50]}"
        )  # Debug log

        resp = MessagingResponse()

        # Handle the message - pass original for better processing
        try:
            response_text = handle_whatsapp_message(from_number, incoming_msg_stripped)
            if not response_text:
                response_text = "Sorry, I didn't understand. Please send 'hi' to start."
        except Exception as e:
            print(f"Error in handle_whatsapp_message: {e}")
            import traceback

            traceback.print_exc()
            response_text = "Sorry, I encountered an error. Please try again or send 'hi' to restart."

        resp.message(response_text)
        return str(resp), 200

    except Exception as e:
        print(f"Error in whatsapp webhook: {e}")
        import traceback

        traceback.print_exc()
        resp = MessagingResponse()
        resp.message("Sorry, I encountered an error. Please try again.")
        return str(resp), 200


"""
API ENDPOINTS
"""


# Unified chatbot API endpoint for web (mirrors WhatsApp behaviour)
@app.route("/api/chatbot/web", methods=["POST"])
def web_chatbot():
    data = request.json or {}
    user_message = data.get("message", "") or ""
    session_id = data.get("session_id", "web_default")

    if not user_message.strip():
        return jsonify({"error": "Message is required"}), 400

    # Use a synthetic phone number so web and WhatsApp share logic but not sessions
    phone_number = f"web-{session_id}"

    try:
        response_text = handle_whatsapp_message(phone_number, user_message.strip())

        # Save chat message
        chat_msg = ChatMessage(
            session_id=session_id,
            user_message=user_message,
            bot_response=response_text,
            source="web",
            timestamp=datetime.utcnow(),
        )
        db.session.add(chat_msg)
        db.session.commit()

        return jsonify(
            {
                "response": response_text,
                "session_id": session_id,
            }
        )
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# Report submission API endpoint
@app.route("/api/report/submit", methods=["POST"])
def submit_report():
    try:
        data = request.json

        # Validate required fields
        if not data.get("age_group") or not data.get("location"):
            return jsonify({"error": "Age group and location are required"}), 400

        # Create report (phone_number is set to 'web' for web submissions)
        # Case ID will be generated similarly to WhatsApp reports
        from whatsapp_bot import generate_case_id

        case_id = generate_case_id()
        report = Report(
            phone_number="web",
            case_id=case_id,
            age_group=data.get("age_group"),
            location=data.get("location"),
            course_program=data.get("course_program"),
            type_of_abuse=data.get("type_of_abuse"),
            gender_of_perpetrator=data.get("gender_of_perpetrator"),
            still_in_danger=data.get("still_in_danger"),
            relationship_with_perpetrator=data.get("relationship_with_perpetrator"),
            what_happened=data.get("what_happened"),
            additional_info=data.get("additional_info"),
            timestamp=datetime.utcnow(),
        )

        db.session.add(report)
        db.session.commit()

        return (
            jsonify({"success": True, "message": "Report submitted successfully"}),
            200,
        )
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 500


# Public statistics API endpoint
@app.route("/api/statistics/public", methods=["GET"])
def public_statistics():
    try:
        total_reports = Report.query.count()

        if total_reports == 0:
            return jsonify({"error": "No reports available"}), 404

        # Age groups
        age_groups_query = (
            db.session.query(Report.age_group, func.count(Report.id))
            .group_by(Report.age_group)
            .all()
        )
        age_groups = {group: count for group, count in age_groups_query if group}

        # Gender ratios
        gender_ratios_query = (
            db.session.query(Report.gender_of_perpetrator, func.count(Report.id))
            .filter(Report.gender_of_perpetrator.isnot(None))
            .group_by(Report.gender_of_perpetrator)
            .all()
        )

        total_with_gender = sum(count for _, count in gender_ratios_query)
        male_count = sum(
            count
            for gender, count in gender_ratios_query
            if gender and "male" in str(gender).lower()
        )
        female_count = sum(
            count
            for gender, count in gender_ratios_query
            if gender and "female" in str(gender).lower()
        )

        gender_ratio = {}
        if total_with_gender > 0:
            if female_count > 0:
                gender_ratio["Female"] = round(
                    (female_count / total_with_gender) * 100, 1
                )
            if male_count > 0:
                gender_ratio["Male"] = round((male_count / total_with_gender) * 100, 1)

        # Top violations by male perpetrators
        male_violations_query = (
            db.session.query(Report.type_of_abuse, func.count(Report.id))
            .filter(Report.gender_of_perpetrator.ilike("%male%"))
            .filter(Report.type_of_abuse.isnot(None))
            .group_by(Report.type_of_abuse)
            .order_by(func.count(Report.id).desc())
            .limit(3)
            .all()
        )
        male_violations = [v for v, _ in male_violations_query if v]

        # Top violations by female perpetrators
        female_violations_query = (
            db.session.query(Report.type_of_abuse, func.count(Report.id))
            .filter(Report.gender_of_perpetrator.ilike("%female%"))
            .filter(Report.type_of_abuse.isnot(None))
            .group_by(Report.type_of_abuse)
            .order_by(func.count(Report.id).desc())
            .limit(3)
            .all()
        )
        female_violations = [v for v, _ in female_violations_query if v]

        # Top 3 violations overall
        top_violations_query = (
            db.session.query(Report.type_of_abuse, func.count(Report.id))
            .filter(Report.type_of_abuse.isnot(None))
            .group_by(Report.type_of_abuse)
            .order_by(func.count(Report.id).desc())
            .limit(3)
            .all()
        )
        top_violations = [v for v, _ in top_violations_query if v]

        # Top 3 locations with their top violation
        locations_query = (
            db.session.query(Report.location, func.count(Report.id))
            .group_by(Report.location)
            .order_by(func.count(Report.id).desc())
            .limit(3)
            .all()
        )

        top_locations = []
        for loc, _ in locations_query:
            if loc:
                top_violation_for_loc = (
                    db.session.query(Report.type_of_abuse, func.count(Report.id))
                    .filter(Report.location == loc)
                    .filter(Report.type_of_abuse.isnot(None))
                    .group_by(Report.type_of_abuse)
                    .order_by(func.count(Report.id).desc())
                    .first()
                )
                if top_violation_for_loc:
                    violation_name = top_violation_for_loc[0]
                    top_locations.append(f"{violation_name} - {loc}")
                else:
                    top_locations.append(loc)

        return jsonify(
            {
                "age_groups": age_groups,
                "gender_ratio": gender_ratio,
                "male_violations": male_violations,
                "female_violations": female_violations,
                "top_violations": top_violations,
                "top_locations": top_locations,
            }
        )
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/admin/api/reports/export")
def export_reports_csv():
    """Export all reports as CSV"""
    # Optional: protect with admin session check
    # For now, keep open or add simple check:
    # if "admin_logged_in" not in session: return redirect(url_for("admin.login"))

    output = io.StringIO()
    writer = csv.writer(output)

    # CSV header
    writer.writerow(
        [
            "case_id",
            "phone_number",
            "age_group",
            "reporter_age",
            "location",
            "course_program",
            "type_of_abuse",
            "gender_of_perpetrator",
            "still_in_danger",
            "relationship_with_perpetrator",
            "what_happened",
            "additional_info",
            "timestamp",
        ]
    )

    for report in Report.query.order_by(Report.timestamp.desc()).all():
        writer.writerow(
            [
                report.case_id or "",
                report.phone_number or "",
                report.age_group or "",
                report.reporter_age or "",
                report.location or "",
                report.course_program or "",
                report.type_of_abuse or "",
                report.gender_of_perpetrator or "",
                report.still_in_danger or "",
                report.relationship_with_perpetrator or "",
                (report.what_happened or "").replace("\n", " "),
                (report.additional_info or "").replace("\n", " "),
                report.timestamp.isoformat() if report.timestamp else "",
            ]
        )

    csv_data = output.getvalue()
    output.close()

    return Response(
        csv_data,
        mimetype="text/csv",
        headers={
            "Content-Disposition": "attachment; filename=reports.csv",
        },
    )


# Web interface routes
@app.route("/therapy")
def therapy_page():
    return render_template("therapy.html")


@app.route("/report")
def report_page():
    return render_template("report.html")


@app.route("/statistics")
def statistics_page():
    return render_template("statistics.html")


@app.route("/physical-help")
def physical_help_page():
    return render_template("physical_help.html")


if __name__ == "__main__":
    import socket

    # Get local IP address
    hostname = socket.gethostname()
    local_ip = socket.gethostbyname(hostname)

    print("\n" + "=" * 60)
    print("🚀 Support Chat Server Starting...")
    print("=" * 60)
    print(f"\n📍 Access your web application at:")
    print(f"   • Local:   http://localhost:5000")
    print(f"   • Network: http://{local_ip}:5000")
    print(f"\n📄 Available Routes:")
    print(f"   • Main Chat:      http://localhost:5000/")
    print(f"   • Therapy:        http://localhost:5000/therapy")
    print(f"   • Report:         http://localhost:5000/report")
    print(f"   • Statistics:     http://localhost:5000/statistics")
    print(f"   • Physical Help:  http://localhost:5000/physical-help")
    print(f"   • Admin Login:    http://localhost:5000/admin/login")
    print(f"\n💡 Template folder: {TEMPLATE_DIR}")
    print(f"   Templates exist: {os.path.exists(TEMPLATE_DIR)}")
    print("\n" + "=" * 60 + "\n")

    app.run(debug=True, host="0.0.0.0", port=5000)
