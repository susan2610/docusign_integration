
frappe.pages["signing-editor"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("Documenso Signing Editor"),
		single_column: true,
	});

	frappe.require("/assets/docusign_integration/js/pdfjs/pdf.min.js").then(() => {
		pdfjsLib.GlobalWorkerOptions.workerSrc =
			"/assets/docusign_integration/js/pdfjs/pdf.worker.min.js";

		$(frappe.render_template("signing_editor")).appendTo(page.body);

		const uploadInput = page.body.find("#signing-pdf-upload");
		const preview = page.body.find("#signing-pdf-preview");
		const signerSelect = page.body.find("#signing-signer");

		const signatureRequestControl = frappe.ui.form.make_control({
			parent: page.body.find("#signature-request-link"),
			df: {
				fieldtype: "Link",
				options: "Signature Request",
				fieldname: "signature_request",
				label: "",
				placeholder: __("Select Signature Request"),
				get_query: () => ({
					filters: {
						status: "Draft"
					}
				})
			},
			render_input: true
		});

		let pdfPageContainer = null;

		uploadInput.on("change", async function () {
			const file = this.files[0];

			if (!file) return;

			if (file.type !== "application/pdf") {
				frappe.msgprint(__("Please select a PDF file."));
				this.value = "";
				return;
			}

			try {
				const pdfData = await file.arrayBuffer();
				const pdf = await pdfjsLib.getDocument({ data: pdfData }).promise;
				const pdfPage = await pdf.getPage(1);
				const viewport = pdfPage.getViewport({ scale: 1.3 });

				const canvas = document.createElement("canvas");
				const context = canvas.getContext("2d");

				canvas.width = viewport.width;
				canvas.height = viewport.height;

				pdfPageContainer = document.createElement("div");
				pdfPageContainer.className = "signing-pdf-page";
				pdfPageContainer.appendChild(canvas);

				preview.empty().append(pdfPageContainer);

				await pdfPage.render({
					canvasContext: context,
					viewport: viewport,
				}).promise;
			} catch (error) {
				console.error("PDF preview error:", error);
				frappe.msgprint(__("Unable to preview this PDF."));
			}
		});

		function addSigningField(type) {
			if (!pdfPageContainer) {
				frappe.msgprint(__("Please upload a PDF first."));
				return;
			}

			const signer = signerSelect.val();
			const field = document.createElement("div");
			const resizeHandle = document.createElement("span");

			field.className = `signing-field signer-${signer}`;
			field.dataset.type = type;
			field.dataset.signer = signer;
			field.style.left = "12%";
			field.style.top = "15%";
			field.style.width = type === "SIGNATURE" ? "25%" : "18%";
			field.style.height = "5%";
			field.textContent = `${type === "SIGNATURE" ? "Signature" : "Date"} - Signer ${signer}`;

			resizeHandle.className = "signing-field-resize";
			field.appendChild(resizeHandle);
			pdfPageContainer.appendChild(field);

			let action = null;
			let startX = 0;
			let startY = 0;
			let startLeft = 0;
			let startTop = 0;
			let startWidth = 0;
			let startHeight = 0;

			field.addEventListener("pointerdown", (event) => {
				if (event.target === resizeHandle) {
					action = "resize";
				} else {
					action = "move";
				}

				const fieldRect = field.getBoundingClientRect();
				const pageRect = pdfPageContainer.getBoundingClientRect();

				startX = event.clientX;
				startY = event.clientY;
				startLeft = (fieldRect.left - pageRect.left) / pageRect.width * 100;
				startTop = (fieldRect.top - pageRect.top) / pageRect.height * 100;
				startWidth = fieldRect.width / pageRect.width * 100;
				startHeight = fieldRect.height / pageRect.height * 100;

				field.setPointerCapture(event.pointerId);
				event.preventDefault();
			});

			field.addEventListener("pointermove", (event) => {
				if (!action) return;

				const pageRect = pdfPageContainer.getBoundingClientRect();
				const deltaX = (event.clientX - startX) / pageRect.width * 100;
				const deltaY = (event.clientY - startY) / pageRect.height * 100;

				if (action === "move") {
					field.style.left = `${Math.max(0, Math.min(100 - startWidth, startLeft + deltaX))}%`;
					field.style.top = `${Math.max(0, Math.min(100 - startHeight, startTop + deltaY))}%`;
				} else {
					field.style.width = `${Math.max(8, Math.min(100 - startLeft, startWidth + deltaX))}%`;
					field.style.height = `${Math.max(3, Math.min(100 - startTop, startHeight + deltaY))}%`;
				}
			});

			field.addEventListener("pointerup", () => {
				action = null;
			});

			field.addEventListener("pointercancel", () => {
				action = null;
			});
		}

		function getSigningFieldPositions() {
			if (!pdfPageContainer) {
				frappe.throw(__("Please upload a PDF first."));
			}

			return Array.from(pdfPageContainer.querySelectorAll(".signing-field")).map((field) => ({
				type: field.dataset.type,
				signer: Number(field.dataset.signer),
				page: 1,
				x: parseFloat(field.style.left),
				y: parseFloat(field.style.top),
				width: parseFloat(field.style.width),
				height: parseFloat(field.style.height),
			}));
		}

		page.body.find("#add-signature-field").on("click", () => {
			addSigningField("SIGNATURE");
		});

		page.body.find("#add-date-field").on("click", () => {
			addSigningField("DATE");
		});

		page.body.find("#save-signing-layout").on("click", () => {
			const signatureRequest = signatureRequestControl.get_value();

			if (!signatureRequest) {
				frappe.msgprint(__("Please select a Signature Request."));
				return;
			}

			const signingFields = getSigningFieldPositions();

			if (signingFields.length !== 4) {
				frappe.msgprint(__("Please add exactly four signing fields: one signature and one date for each signer."));
				return;
			}

			frappe.call({
				method: "docusign_integration.services.signing.save_signing_fields",
				args: {
					signature_request: signatureRequest,
					signing_fields: JSON.stringify(signingFields),
				},
				callback: (response) => {
					if (response.message && response.message.success) {
						frappe.show_alert({
							message: __("Signing layout saved successfully."),
							indicator: "green",
						});
					}
				},
			});
		});
	});
};
